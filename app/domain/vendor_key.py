from dataclasses import dataclass
import unicodedata
import re

@dataclass(frozen=True)
class VendorKey:
    key: str | None
    display: str | None
    channel: str | None
    is_person: bool

CITY_NAMES = {"bangalore", "delhi", "mumbai", "pune", "chennai", "hyderabad", "kolkata", "ahmedabad"}

def is_person_to_person(raw: str | None) -> bool:
    res = normalize_vendor(raw)
    return res.is_person if res else False

def normalize_vendor(raw: str | None) -> VendorKey:
    if not raw or raw.lower() in ("unknown vendor", "unknown"):
        return VendorKey(None, None, None, False)

    val = unicodedata.normalize('NFKC', raw).casefold()
    tokens = re.split(r'[/|\-]', val)

    channel = None
    if tokens and tokens[0] in {"upi", "neft", "imps", "pos", "atm", "ach", "nach", "rtgs"}:
        channel = tokens[0]

    raw_tokens = []
    for t in tokens:
        raw_tokens.extend(t.split())

    seen = set()
    clean_tokens = []
    stop_tokens = {
        "upi", "p2m", "p2a", "imps", "neft", "rtgs", "pos", "ecom", "ach", "nach", "atm", "pur", "dr", "cr",
        "hdfc", "axis", "ybl", "ibl", "paytm", "okaxis", "pvt", "ltd", "limited", "india", "bank", "payment", "transfer"
    }

    for t in raw_tokens:
        t_norm = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode('ascii').casefold()
        if not t_norm or re.match(r'^\d{6,}$', t_norm) or re.match(r'^[a-z]{4}\d{9,}$', t_norm):
            continue
        if t_norm in stop_tokens or t_norm.startswith("axisp"):
            continue
        if t_norm in CITY_NAMES:
            continue
        if "@" in t_norm:
            t_norm = t_norm.split("@")[0]
            t_norm = re.sub(r'\d+$', '', t_norm)
        t_norm = re.sub(r'\d+$', '', t_norm)

        if t_norm and t_norm not in seen and t_norm != 'd':
             seen.add(t_norm)
             clean_tokens.append(t_norm)

    if channel == "atm" and any("cash" in t.casefold() for t in raw_tokens):
        clean_tokens = ["atm", "cash"]

    is_person = False
    if channel == "upi" and "p2a" in tokens:
        is_person = True
    elif channel in ("upi", "imps") and not any(t in ("p2m", "merchant") for t in tokens):
        if any("@" in t for t in tokens):
            is_person = True

    key_str = " ".join([t for t in clean_tokens if t])
    if len(key_str) < 3 or key_str in ("upi", "payment", "transfer"):
        return VendorKey(None, None, channel, False)

    return VendorKey(key=key_str, display=key_str.title(), channel=channel, is_person=is_person)
