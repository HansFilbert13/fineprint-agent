from fineprint.agent.researcher import WEB_PAGE_LIMIT, trim_hits, trim_page


def test_menus_and_link_addresses_go_but_the_words_stay():
    page = """![Logo](https://x/logo.svg)
- [All news](https://x/news "All news")
# [SFC seeks disqualification orders against former directors](https://x/1)
The court may [disqualify](https://x/2) a director."""
    text = trim_page(page)
    assert "All news" not in text and "https" not in text
    assert "SFC seeks disqualification orders against former directors" in text
    assert "The court may disqualify a director." in text


def test_a_long_page_is_cut_and_says_so():
    text = trim_page("word " * 10000)
    assert len(text) < WEB_PAGE_LIMIT + 100 and "Page cut here" in text


def test_search_previews_are_short():
    assert len(trim_hits([{"url": "u", "snippet": "a " * 900}])[0]["snippet"]) == 300
