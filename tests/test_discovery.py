from shared.discovery import build_candidate_feed_urls, discover_feed_candidates


def test_build_candidate_feed_urls_includes_common_paths():
    urls = build_candidate_feed_urls("https://example.com/posts/abc")
    assert "https://example.com/feed" in urls
    assert "https://example.com/rss.xml" in urls


def test_build_candidate_feed_urls_keeps_feed_like_sources():
    urls = build_candidate_feed_urls("https://example.com/atom.xml")
    assert "https://example.com/atom.xml" in urls


def test_discover_feed_candidates_empty_topic_returns_empty():
    assert discover_feed_candidates("", max_candidates=5) == []
