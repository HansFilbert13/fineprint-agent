from fineprint.tools.web import tier_for


def test_known_domains_and_subdomains():
    assert tier_for("https://www.hkma.gov.hk/eng/") == 1
    assert tier_for("https://apps.sfc.hk/edistributionWeb/x") == 1
    assert tier_for("https://news.rthk.hk/rthk/en/") == 2
    assert tier_for("https://dealroom.co/lists/startups-hong-kong/") == 3


def test_unlisted_domains_are_refused():
    assert tier_for("https://www.hkexnews.hk/") is None
    assert tier_for("https://example.com/") is None
    # a look-alike must not match
    assert tier_for("https://hkma.gov.hk.evil.example/") is None
    assert tier_for("https://nothkma.gov.hk/") is None
