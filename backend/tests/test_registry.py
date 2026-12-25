import inspect

from fineprint.tools import TOOLS

EXPECTED = {
    "list_documents",
    "get_page",
    "search_text",
    "get_table",
    "calculate",
    "lookup_rule",
    "web_search",
    "fetch_url",
}


def test_exactly_the_eight_tools():
    assert set(TOOLS) == EXPECTED


def test_every_tool_has_a_docstring():
    for name, fn in TOOLS.items():
        assert inspect.getdoc(fn), f"{name} needs a docstring (the LLM reads it)"
