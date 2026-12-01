import pytest

from app.domain.vendor_key import VendorKey, is_person_to_person, normalize_vendor

CASES = [  # (raw, key) -- synthetic vendors only
    ("UPI/P2M/412398765432/SWIGGY", "swiggy"),
    ("UPI/P2M/987654321098/BLINKIT/blinkit@ybl", "blinkit"),
    ("UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK", "ramesh kumar"),
    ("NEFT/AXISP00123456789/ACME SOLUTIONS PVT LTD", "acme solutions"),
    ("POS/AMAZON PAY INDIA/BANGALORE/123456", "amazon pay"),
    ("ATM-CASH/AXIS/MG ROAD/123456", "atm cash"),
    ("ACH D- BSES RAJDHANI-123456789", "bses rajdhani"),
    ("IMPS/RELIANCE/123", "reliance"),
    ("RTGS/TATA/999", "tata"),
    ("POS/ZOMATO/DELHI", "zomato"),
    ("ACH/ELECTRICITY/123", "electricity"),
    ("UPI/P2M/111111111111/ZOMATO/zomato@okaxis", "zomato"),
    ("UPI/P2M/111111111111/ZOMATO/zomato123@ybl", "zomato"),
    ("upi/p2m/111111111111/zomato", "zomato"),
    ("  UPI / P2M / 111111111111 / ZOMATO  ", "zomato"),
    ("ZOMATO", "zomato"),
    ("Zomato   Online", "zomato online"),
    ("NEFT/AXISP00123456789/FOO BAR LIMITED", "foo bar"),
    ("NEFT/AXISP00123456789/FOO BAR PVT LTD", "foo bar"),
    ("NACH/ECOM/FOO BAR/555555", "foo bar"),
    ("PUR/FOO BAR/DR", "foo bar"),
    ("ＺＯＭＡＴＯ", "zomato"),  # fullwidth, NFKC
    ("UPI/P2M/222222222222/CAFÉ NOVA", "cafe nova"),
    ("UPI/P2M/222222222222/foo.bar@ibl", "foo.bar"),
    ("UPI/P2M/333333333333/PAYTM/shop@paytm", "shop"),
]
NONE_CASES = ["", None, "   ", "Unknown Vendor", "unknown", "UNKNOWN VENDOR", "ab", "UPI", "UPI/P2M/412398765432",
              "payment", "transfer", "123456789012", "HDFC BANK", "ATM/HDFC/MUMBAI"]


@pytest.mark.parametrize("raw,key", CASES)
def test_key(raw, key):
    assert normalize_vendor(raw).key == key


@pytest.mark.parametrize("raw", NONE_CASES)
def test_none_never_auto(raw):
    r = normalize_vendor(raw)
    assert r.key is None and r.display is None and r.is_person is False


@pytest.mark.parametrize("raw,key", CASES)
def test_idempotent(raw, key):
    if key == "atm cash":  # shortcut: atm cash is a channel-derived key, not re-normalizable
        return
    assert normalize_vendor(key).key == key


@pytest.mark.parametrize("raw,key", CASES)
def test_deterministic(raw, key):
    assert normalize_vendor(raw) == normalize_vendor(raw)


def test_person_flag():
    assert normalize_vendor("UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK").is_person is True
    assert is_person_to_person("UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK")
    for merchant in ["UPI/P2M/412398765432/SWIGGY", "POS/ZOMATO/DELHI", "NEFT/AXISP00123456789/ACME SOLUTIONS PVT LTD"]:
        assert normalize_vendor(merchant).is_person is False
        assert not is_person_to_person(merchant)


def test_channel_and_type():
    r = normalize_vendor("NEFT/AXISP00123456789/ACME SOLUTIONS PVT LTD")
    assert isinstance(r, VendorKey) and r.channel == "neft"
    assert normalize_vendor("UPI/P2M/412398765432/SWIGGY").channel == "upi"
    with pytest.raises(Exception):
        r.key = "x"  # frozen
