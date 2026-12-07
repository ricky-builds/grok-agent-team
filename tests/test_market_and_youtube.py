import pandas as pd

import amazon_bsr
import amz_common
import gtrends
import google_suggest
import yt_shorts

PAGE = '''<span id="productTitle">Demo Book</span><div id="corePrice_feature_div"><span class="a-offscreen">9,99 €</span></div>
<li><span>Posizione nella classifica Bestseller di Amazon: </span> n. 12.345 in Libri (<a>Visualizza i Top 100</a>)
<ul class="zg_hrsr"><li>n. 12 in Diari</li></ul></li>
<span id="acrCustomerReviewText">(1.234)</span><span id="acrPopover" title="4,5 su 5 stelle">'''


def test_bsr_parse():
    d = amazon_bsr.parse("B000", PAGE)
    assert (d["title"], d["price"], d["bsr_main"], d["bsr_main_cat"]) == ("Demo Book", "9,99 €", "12345", "Libri")
    assert d["subcats"] == "#12 Diari" and d["reviews"] == "1234" and d["rating"] == "4,5"


def test_bsr_parse_missing_title_is_flagged():
    assert amazon_bsr.parse("B000", "<html></html>")["status"].startswith("page without title")


def test_block_detection():
    assert amz_common.detect_block(503, "") == "HTTP 503"
    assert amz_common.detect_block(200, "x" * 100).startswith("page too short")
    assert amz_common.detect_block(200, "<html>" + "a" * 6000 + "</html>") is None
    assert amz_common.to_int("1.234") == 1234 and amz_common.to_int("n/a") is None


def test_trends_groups_and_rescale():
    groups, bridge = gtrends.make_groups(list("abcdefghi"))
    assert bridge == "a" and all(g[0] == "a" and len(g) <= 5 for g in groups)
    assert sorted({k for g in groups for k in g}) == list("abcdefghi")
    assert gtrends.make_groups(["a", "b"]) == ([["a", "b"]], None)
    assert gtrends.rescale_factor(50, 100) == 2.0
    assert gtrends.rescale_factor(0, 100) is None


def test_trends_stats():
    idx = pd.date_range("2026-01-01", periods=3)
    s = pd.Series([10.0, 40.0, 20.0], index=idx)
    st = gtrends.stats(s, None)
    assert st["max"] == 40.0 and st["max_date"] == "2026-01-02" and st["last"] == 20.0
    assert gtrends.stats(None, None)["mean"] is None


def test_suggest_expansions():
    q = google_suggest.expansions("seed", az=True, prefix=True)
    assert q[0] == ("", "seed") and ("+a", "seed a") in q and ("z+", "z seed") in q and len(q) == 1 + 26 + 26


def test_youtube_helpers():
    assert yt_shorts.vid_id("https://youtube.com/shorts/abcdefghijk?feature=share") == "abcdefghijk"
    assert yt_shorts.vid_id("https://youtu.be/abcdefghijk") == "abcdefghijk"
    assert yt_shorts.iso_duration("PT1M5S") == 65 and yt_shorts.iso_duration("PT45S") == 45
    row = yt_shorts.row({"id": "abcdefghijk", "snippet": {"title": "t", "channelTitle": "c", "publishedAt": "2026-01-02T00:00:00Z"},
                         "statistics": {"viewCount": "200", "likeCount": "10"}, "contentDetails": {"duration": "PT30S"}})
    assert row["like_view_pct"] == 5.0 and row["comments"] is None and row["duration_s"] == 30
