"""A fake LLM and fake tools, so tests need no API key."""
from fineprint.contract import Citation, DocumentInfo, failure, success


class FakeLLM:
    """Gives prepared replies, in order, for each role."""

    def __init__(self, replies):
        self.replies = {role: list(items) for role, items in replies.items()}
        self.prompts = []
        self.usage = {"input": 0, "output": 0}

    def ask(self, role, prompt, reply_type):
        self.prompts.append((role, prompt))
        if not self.replies.get(role):
            raise AssertionError(f"no reply left for {role}")
        reply = self.replies[role].pop(0)
        assert isinstance(reply, reply_type)
        return reply


PAGES = {
    ("loan-application", 1): "Revenue was HK$120 million in 2025.",
    ("annual-report", 1): "Audited revenue was HK$95 million in 2025.",
}


def fake_list_documents():
    docs = [
        DocumentInfo(doc_id=doc_id, name=f"{doc_id}.pdf", pages=1, kind="pdf")
        for doc_id, _ in PAGES
    ]
    return success(docs)


def fake_get_page(doc_id, page):
    text = PAGES.get((doc_id, page))
    if text is None:
        return failure(f"no page {page} in {doc_id}")
    citation = Citation(
        source_id=doc_id, kind="upload", locator=f"p.{page}", quote=text, tier=1
    )
    return success(text, [citation])


FAKE_TOOLS = {"list_documents": fake_list_documents, "get_page": fake_get_page}