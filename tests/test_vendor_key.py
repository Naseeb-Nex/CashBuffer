from app.domain.vendor_key import normalize_vendor

def test_normalize_vendor():
    assert normalize_vendor("UPI/Flipkart/123456789") == "flipkart"
    assert normalize_vendor("P2M/Amazon Pay") == "amazon pay"
    assert normalize_vendor("NEFT-HDFC BANK-TRANSFER") is None
    assert normalize_vendor("TEST@OKAXIS") == "test"
    assert normalize_vendor("PVT LTD LIMITED") is None
    assert normalize_vendor("") is None
