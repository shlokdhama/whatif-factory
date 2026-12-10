from pipeline.logic import find_outliers, media_metric, median_or_none


def reel(i, views=None, likes=None, comments=None):
    return {"id": str(i), "media_product_type": "REELS", "view_count": views, "like_count": likes, "comments_count": comments}


def test_median():
    assert median_or_none([1, 3, 2]) == 2
    assert median_or_none([1, 2, 3, 4]) == 2.5
    assert median_or_none([]) is None
    assert median_or_none([None, 5]) == 5


def test_outliers_by_views():
    media = [reel(i, views=100) for i in range(29)] + [reel(99, views=1000)]
    med, metric, outs = find_outliers(media, 10)
    assert med == 100 and metric == "views"
    assert [o["id"] for o in outs] == ["99"]
    assert outs[0]["multiple"] == 10.0


def test_just_below_threshold_is_not_outlier():
    media = [reel(i, views=100) for i in range(29)] + [reel(99, views=999)]
    assert find_outliers(media, 10)[2] == []


def test_falls_back_to_engagement_when_views_missing():
    media = [reel(i, likes=50, comments=50) for i in range(10)] + [reel(10, views=5000, likes=1500, comments=500)]
    med, metric, outs = find_outliers(media, 10)
    assert metric == "engagement" and med == 100
    assert [o["id"] for o in outs] == ["10"]


def test_non_reels_ignored_and_empty():
    assert find_outliers([{"id": "1", "media_product_type": "FEED", "media_type": "IMAGE", "view_count": 5}], 10) == (None, "none", [])
    assert find_outliers([], 10) == (None, "none", [])


def test_outliers_sorted_by_multiple():
    media = [reel(i, views=100) for i in range(20)] + [reel(50, views=1500), reel(51, views=3000)]
    assert [o["id"] for o in find_outliers(media, 10)[2]] == ["51", "50"]


def test_media_metric():
    assert media_metric({"view_count": 7}) == (7.0, "views")
    assert media_metric({"like_count": 3, "comments_count": 1}) == (4.0, "engagement")
    assert media_metric({}) == (None, "none")
