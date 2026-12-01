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


# Different merchants must NEVER share a key (a wrong key = a wrong auto-category).
PAIRS = [
    ("Axis Mutual Fund", "Axis Bank Charges"), ("HDFC Bank Charges", "HDFC Mutual Fund"),
    ("Paytm Payments Bank fee", "Paytm Mall"), ("Bank of India ATM fee", "Bank of India Home Loan"),
    ("Coca-Cola", "Coca Cola Store"), ("Mc-Donald", "Mc Donald Hotels"), ("T-Mobile", "T Systems"),
    ("7-Eleven", "7 Star Mart"), ("Agoda2", "Agoda"), ("Studio54", "Studio"), ("Route66", "Route"),
    ("Bigbasket2", "Bigbasket"), ("Delhi Darbar", "Mumbai Darbar"), ("Pos Systems", "Neft Systems"),
    ("India Today", "Today"), ("Payment Gateway Co", "Transfer Gateway Co"), ("Axis Pharmacy", "HDFC Pharmacy"),
    ("UPI/P2M/1/Alpha Foods", "UPI/P2M/1/Beta Foods"), ("Kotak Securities", "Kotak Mahindra Prime"),
    ("Yes Madam", "Yes Mart"), ("Union Cafe", "Union Garage"),
]


@pytest.mark.parametrize("a,b", PAIRS)
def test_collision_pairs(a, b):
    ka, kb = normalize_vendor(a).key, normalize_vendor(b).key
    assert ka is not None and kb is not None and ka != kb


@pytest.mark.parametrize("raw", ["HDFC Bank", "Axis Bank", "Paytm Payments Bank", "Bank of India", "paytm", "UPI/P2M/1/HDFC BANK"])
def test_bank_only_is_none(raw):
    assert normalize_vendor(raw).key is None


@pytest.mark.parametrize("raw,key", [("Coca-Cola", "coca-cola"), ("7-Eleven", "7-eleven"), ("T-Mobile", "t-mobile"),
                                     ("Agoda2", "agoda2"), ("Studio54", "studio54"), ("Route66", "route66"),
                                     ("UPI/P2M/111111111111/Bigbasket2", "bigbasket2")])
def test_hyphens_and_digits_kept(raw, key):
    assert normalize_vendor(raw).key == key


def test_vpa_trailing_digits_only_for_local_part():
    assert normalize_vendor("shop99@ybl").key == "shop"
    assert normalize_vendor("UPI/P2M/1/Agoda2/agoda2@ybl").key == "agoda2"


def test_person_rule_narrow():
    assert normalize_vendor("UPI/P2M/1/foo@ybl").is_person is False
    assert normalize_vendor("UPI/9876543210@ybl").is_person is True
    assert normalize_vendor("UPI/P2M/9876543210@ybl").is_person is False
    assert normalize_vendor("IMPS/RELIANCE/123").is_person is False
    assert normalize_vendor("zomato@okaxis").is_person is False
