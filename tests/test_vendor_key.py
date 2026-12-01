from app.domain.vendor_key import normalize_vendor, VendorKey
import pytest

def test_plan_examples():
    assert normalize_vendor("UPI/P2M/412398765432/SWIGGY").key == "swiggy"
    assert normalize_vendor("UPI/P2M/987654321098/BLINKIT/blinkit@ybl").key == "blinkit"
    res = normalize_vendor("UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK")
    assert res.key == "ramesh kumar"
    assert res.is_person is True
    assert normalize_vendor("NEFT/AXISP00123456789/ACME SOLUTIONS PVT LTD").key == "acme solutions"
    assert normalize_vendor("POS/AMAZON PAY INDIA/BANGALORE/123456").key == "amazon pay"
    assert normalize_vendor("ATM-CASH/AXIS/MG ROAD/123456").key == "atm cash"
    assert normalize_vendor("ACH D- BSES RAJDHANI-123456789").key == "bses rajdhani"
    assert normalize_vendor("Unknown Vendor").key is None
    assert normalize_vendor("").key is None

def test_variations():
    assert normalize_vendor("IMPS/RELIANCE/123").key == "reliance"
    assert normalize_vendor("RTGS/TATA/999").key == "tata"
    assert normalize_vendor("ATM/HDFC/MUMBAI").key is None
    assert normalize_vendor("POS/ZOMATO/DELHI").key == "zomato"
    assert normalize_vendor("ACH/ELECTRICITY/123").key == "electricity"
