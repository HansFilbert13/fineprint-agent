"""Names must never reach an online model, and must come back in the answer."""
import json
import re

import docx
import pytest
from fakes import FAKE_TOOLS, FakeLLM
from private_documents import DOCUMENTS
from pydantic import BaseModel
from test_run import make_llm

from fineprint import config
from fineprint.agent import checks, followup, ratios, researcher, skeptic, writer
from fineprint.agent.privacy import Mask, PrivacyError, PrivateLLM
from fineprint.agent.run import CreditReview, read_everything, ready_tools
from fineprint.contract import Citation, success
from fineprint.outputs.case import Case
from fineprint.outputs.memo import build_memo
from fineprint.outputs.sample import PACKAGE
from fineprint.tools.finance import load_rules

CODE = re.compile(r"\[[A-Z_]+_\d+[A-Z]?\]")
FIGURE = re.compile(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?%")


class Reply(BaseModel):
    text: str
    more: dict[str, list[str]] = {}


class Echo:
    """An online model that remembers what it was sent."""

    def __init__(self, reply=None):
        self.prompts, self.reply = [], reply

    def ask(self, role, prompt, reply_type):
        self.prompts.append(prompt)
        return self.reply or Reply(text=prompt)


def masked(*texts, also=()):
    mask = Mask(also)
    mask.read(texts)
    return mask


def visible(name, hidden):
    """True if any word of the name can still be read."""
    left = CODE.sub(" ", hidden)
    if not name.isascii():
        return name in left
    ordinary = {"bank", "the", "and", "company", "road", "medical", "shipping"}
    return any(
        re.search(rf"(?<![A-Za-z\d]){re.escape(word)}(?![A-Za-z\d])", left)
        for word in re.findall(r"[A-Za-z]{3,}|\d{3,}", name) if word.lower() not in ordinary
    )


@pytest.mark.parametrize("name", DOCUMENTS)
def test_names_are_hidden_and_figures_are_not(name):
    text, private, _ = DOCUMENTS[name]
    mask = masked(text)
    hidden = mask.hide(text)
    assert [word for word in private if visible(word, hidden)] == []
    assert FIGURE.findall(hidden) == FIGURE.findall(text)
    assert mask.show(hidden).split() == text.split() or mask.show(hidden).lower().split() == text.lower().split()
    assert mask.leaks(hidden) == []


def test_the_example_company_is_hidden_on_every_page(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", PACKAGE)
    texts = read_everything(ready_tools())
    mask = masked(*texts)
    everything = mask.hide("\n".join(texts))
    for name in ("Harbourline", "Demo Chan", "Demo Wong", "Demo Ho", "Demo Lee", "Demo Supplies"):
        assert name.lower() not in everything.lower()
    assert "212,000" in everything and "Total borrowings" in everything


def test_our_own_instructions_are_never_changed(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", PACKAGE)
    mask = masked(*read_everything(ready_tools()), *(text for text, *_ in DOCUMENTS.values()))
    rules = load_rules()
    texts = [m.RULES for m in (researcher, ratios, writer, followup, skeptic)] + [researcher.PLAN_TASK]
    texts += [*checks.CHECKS.values(), *(f"{r.rule_id}: {r.title}. {r.description}" for r in rules.values())]
    texts += [researcher.describe_tools(ready_tools()), ", ".join(ratios.figure_names(rules))]
    assert [text for text in texts if mask.hide(text) != text] == []


def test_the_same_person_has_the_same_number():
    mask = masked("Mr. Leung Ka Ho, Raymond (Chairman)\nMs. Ho Wing Shan", "Signed by LEUNG KA HO and Raymond Leung")
    hidden = mask.hide("Leung Ka Ho, Raymond | LEUNG KA HO | Raymond Leung | Ho Wing Shan")
    numbers = [re.sub(r"\D", "", code) for code in CODE.findall(hidden)]
    assert len(numbers) == 4 and len(set(numbers[:3])) == 1 and numbers[3] != numbers[0]
    assert mask.show(hidden).lower() == "leung ka ho, raymond | leung ka ho | raymond leung | ho wing shan"


def test_a_name_comes_back_as_it_was_printed():
    """The quote check needs the exact words of the page."""
    mask = masked("Chi Ho Development Holdings Limited (“the Company”). Mr. Leung Ka Ho, Raymond")
    for text in ("Chi Ho\nDevelopment Holdings Limited", "Leung Ka Ho Raymond", "Leung Ka Ho, Raymond", "Chi-Ho Development"):
        assert " ".join(mask.show(mask.hide(text)).split()) == " ".join(text.split())
        assert CODE.search(mask.hide(text))


def test_a_name_over_two_lines_of_a_table_is_found():
    text = "Diamond Step Ventures The BVI US$22 100 Investment holding\nLimited* 26 September 2016"
    assert "Diamond" not in masked(text).hide(text)


def test_small_changes_to_a_code_are_forgiven():
    mask = masked("Ms. Ho Wing Shan resigned.")
    for code in ("[PERSON_1]", "PERSON_1", "[Person 1]", "[person_1]"):
        assert mask.show(f"{code} resigned") == "Ho Wing Shan resigned"
    assert mask.show("[PERSON_12] resigned") == "[PERSON_12] resigned"


def test_the_user_can_hide_more():
    text = "the borrower, bamboo garden restaurant, is owned by simon"
    assert "bamboo garden" in masked(text).hide(text)
    hidden = masked(text, also=["bamboo garden", "simon"]).hide(text)
    assert "bamboo" not in hidden and "simon" not in hidden


def test_the_model_sees_codes_and_we_see_names():
    mask = masked("Ms. Ho Wing Shan")
    online = Echo(Reply(text="[PERSON_1] signed", more={"by": ["[PERSON_1]"]}))
    reply = PrivateLLM(online, mask).ask("writer", "Who signed? Ho Wing Shan", Reply)
    assert reply == Reply(text="Ho Wing Shan signed", more={"by": ["Ho Wing Shan"]})
    assert "Ho Wing Shan" not in online.prompts[0] and "Copy the codes exactly" in online.prompts[0]


@pytest.mark.parametrize("prompt", ["Write to someone@example.com", "HKID A123456(7)", "H-o-W_i_n_g-S-h-a-n"])
def test_nothing_is_sent_if_something_private_is_left(prompt):
    online = Echo()
    with pytest.raises(PrivacyError, match="Nothing was sent"):
        PrivateLLM(online, masked("Ms. Ho Wing Shan")).ask("writer", prompt, Reply)
    assert online.prompts == []


def test_a_whole_review_never_sends_a_name(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", PACKAGE)
    tools = {n: t for n, t in ready_tools().items() if n not in ("web_search", "fetch_url")}
    llm = FakeLLM({
        "researcher": [researcher.Plan(checks=["Directors"]), researcher.NextStep(claims=[researcher.FoundClaim(
            check_id="C03", text="[PERSON_1] is a director",
            quotes=[researcher.FoundQuote(source=8, quote="Ms [PERSON_1], Chairperson", origin="borrower", supports=True)],
        )])],
        "skeptic": [skeptic.Review(reason="[PERSON_1] is named", verdict="supports")],
        "accountant": [ratios.Figures()],
        "writer": [writer.Draft(type="question", check_id="C03", title="About [PERSON_1]", explanation="x", follow_up="y")],
    })
    review = CreditReview(llm, tools, tmp_path, hide_names=True)
    seen = []
    review.trace.listener = lambda event, details: seen.append(details.get("request", ""))
    (claim,) = review.start("Check this loan application before we lend.")
    assert claim.text == "Demo Chan is a director" and claim.evidence[0].citation.quote == "Ms Demo Chan, Chairperson"
    review.decide({claim.claim_id: "confirmed"})
    assert review.findings[0].title == "About Demo Chan"
    sent = " ".join(prompt for _, prompt in llm.prompts)
    assert "[PERSON_1]" in sent and not re.search(r"Demo Chan|Harbourline", sent, re.I)
    # The log on the screen shows what was really sent. The file on this computer has the names.
    assert not re.search(r"Demo Chan|Harbourline", " ".join(seen), re.I)
    events = [json.loads(line) for line in review.trace.path.read_text().splitlines()]
    assert any("Demo Chan" in json.dumps(e.get("reply", "")) for e in events)


BORROWER = "Chi Ho Development Holdings Limited\n駿昊發展控股有限公司\nMs. Ho Wing Shan"
NEWS = "https://news.example/a/CHI%2520HO%2520DEV"


def web_review(tmp_path, *replies):
    """A review that may search the web. Returns it, its model and what the search service got."""
    asked = []

    def web_search(query: str, max_results: int = 5):
        """Search."""
        asked.append(query)
        hit = {"url": NEWS, "title": "駿昊發展控股有限公司", "snippet": "Petition against Chi Ho. Sun Hung Kai was not involved."}
        return success([hit])

    def fetch_url(url: str):
        """Read a page."""
        asked.append(url)
        return success("Chi Ho Development Holdings Limited is sued by Sun Hung Kai.", [
            Citation(source_id=url, kind="web", locator="Chi Ho news", quote="Chi Ho", tier=2)])

    llm = FakeLLM({"researcher": [researcher.Plan(checks=["News"]), *replies, researcher.NextStep()], "accountant": [ratios.Figures()]})
    review = CreditReview(llm, FAKE_TOOLS | {"web_search": web_search, "fetch_url": fetch_url}, tmp_path, hide_names=True)
    assert review.mask
    review.mask.read([BORROWER])
    return review, llm, asked


def call(tool, **arguments):
    return researcher.NextStep(tool_call=researcher.ToolCall(tool=tool, arguments=arguments))


def test_the_search_gets_the_name_and_the_model_gets_a_code(tmp_path):
    company = masked(BORROWER).hide("Chi Ho Development Holdings Limited")
    review, llm, asked = web_review(tmp_path, call("web_search", query=f"{company} petition"), call("fetch_url", url="[WEBSITE_1]"))
    review.start("Check this")
    assert asked == ["Chi Ho Development Holdings Limited petition", NEWS]
    sent = " ".join(prompt for _, prompt in llm.prompts)
    # Also not in the address, and not as \\u99ff for a Chinese letter.
    assert not re.search(r"chi.{0,6}ho|駿昊|99ff|Ho Wing Shan", sent, re.I)
    assert "Sun Hung Kai" in sent  # public, and nothing to do with the borrower's files


@pytest.mark.parametrize("text", ["CHI%2520HO%2520DEVELOPMENT", r"\u99ff\u660a\u767c\u5c55\u63a7\u80a1\u6709\u9650\u516c\u53f8"])
def test_a_name_written_in_code_is_a_leak(text):
    assert masked(BORROWER).leaks(text)


def test_a_piece_of_a_company_name_is_no_name():
    assert masked("SUN HUNG KAI & CO. LIMITED").leaks("C O. LIMITED") == []


@pytest.mark.parametrize("hidden, words", [(True, "replaced by codes"), (False, "turned the privacy filter off"), (None, "")])
def test_the_memo_says_if_names_were_hidden(tmp_path, hidden, words):
    path = build_memo(Case(run_id="r", names_hidden=hidden), folder=tmp_path)
    text = "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    assert words in text and ("personal details" in text) is (hidden is not None)


def test_only_an_online_model_needs_it(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "fake")
    monkeypatch.setattr(config, "HIDE_NAMES", True)
    assert CreditReview(tools=FAKE_TOOLS, run_dir=tmp_path).mask
    monkeypatch.setattr(config, "HIDE_NAMES", False)
    assert CreditReview(tools=FAKE_TOOLS, run_dir=tmp_path).mask is None


def test_a_chinese_name_with_spaces_is_hidden_too():
    mask = Mask()
    mask.read(["示範貿易控股有限公司"])
    hidden = mask.hide("示 範 貿 易 控 股 有 限 公 司\n(Incorporated in Hong Kong)")
    assert "示" not in hidden and mask.leaks(hidden) == [] and mask.show(hidden).startswith("示")


def test_the_start_of_an_ordinary_word_is_not_a_leak():
    """A PDF can lose letters, and then half a word looks like a name."""
    mask = Mask(["Impairme"])
    assert mask.leaks("Impairment loss on receivables") == []
    assert mask.leaks("Impairme") == ["Impairme"] and mask.leaks("ImpairmeXy") == ["Impairme"]
