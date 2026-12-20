from src.price_watch import review_decision


def test_lower_competitor_amount_needs_review():
    report = review_decision(120, 99, "https://shop.example/item")

    assert report.needs_review is True
    assert report.source_url == "https://shop.example/item"
