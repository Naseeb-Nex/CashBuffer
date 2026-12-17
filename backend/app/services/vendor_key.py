"""Deterministic vendor_key normalizer (stdlib only, no DB)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class VendorKey:
    key: str | None
    display: str | None
    channel: str | None
    is_person: bool


CHANNELS = {
    "upi",
    "neft",
    "imps",
    "pos",
    "atm",
    "ach",
    "nach",
    "rtgs",
    "p2m",
    "p2a",
    "ecom",
    "pur",
    "dr",
    "cr",
}
CITY_NAMES = {
    "bangalore",
    "delhi",
    "mumbai",
    "pune",
    "chennai",
    "hyderabad",
    "kolkata",
    "ahmedabad",
}
# Words that, when they are ALL a key has, mean "just a bank": key None (never auto).
BANKISH = {
    "hdfc",
    "axis",
    "icici",
    "sbi",
    "kotak",
    "paytm",
    "payments",
    "bank",
    "of",
    "india",
    "ltd",
    "limited",
    "yes",
    "idfc",
    "first",
    "union",
    "canara",
    "pnb",
    "ybl",
    "ibl",
    "okaxis",
}
LEGAL_SUFFIX = {"pvt", "ltd", "limited", "private", "llp", "inc", "corp"}
STOP_KEYS = {"upi", "payment", "payments", "transfer"}


def _ascii(s: str) -> str:
    return (
        unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", s))
        .encode("ascii", "ignore")
        .decode()
        .casefold()
    )


def _is_ref(seg: str) -> bool:
    c = seg.replace(" ", "")
    return bool(
        re.fullmatch(r"\d+", c)
        or re.fullmatch(r"[a-z]{4}\d{9,}", c)
        or re.fullmatch(r"axisp\w*\d+", c)
    )


def _strip_suffix(tokens: list[str]) -> list[str]:
    while len(tokens) > 1 and tokens[-1] in LEGAL_SUFFIX:
        tokens = tokens[:-1]
    if len(tokens) > 2 and tokens[-1] == "india" and tokens[-2] != "of":
        tokens = tokens[:-1]
    return tokens


def normalize_vendor(raw: str | None) -> VendorKey:
    """Normalize a raw merchant/narration string into a deterministic VendorKey."""
    none = VendorKey(None, None, None, False)
    if not raw or not raw.strip():
        return none
    val = re.sub(r"\s+", " ", _ascii(raw)).strip()
    if val in ("unknown vendor", "unknown"):
        return none
    # channel prefix glued with '-' (ATM-CASH); dashes split only with spaces or before long refs
    val = re.sub(r"^(upi|neft|imps|pos|atm|ach|nach|rtgs)-", r"\1/", val)
    val = re.sub(r"-(?=\d{6,}\b)", "/", val)
    segs = [s.strip() for s in re.split(r"[/|]|\s-\s?|-\s", val)]
    segs = [s for s in segs if s]

    channel = None
    if segs:
        first = segs[0].split()
        if first[0] in CHANNELS and all(t in ("d", "c") for t in first[1:]):
            channel = first[0]
    if val == "atm cash" or channel == "atm":
        ok = val == "atm cash" or any(s == "cash" for s in segs)
        return (
            VendorKey("atm cash", "Atm Cash", "atm", False)
            if ok
            else VendorKey(None, None, "atm", False)
        )

    p2a = channel == "upi" and "p2a" in segs
    names, vpas = [], []
    for s in segs:
        toks = s.split()
        if (
            s in CHANNELS
            or _is_ref(s)
            or s in CITY_NAMES
            or (toks[0] in CHANNELS and all(t in ("d", "c") for t in toks[1:]))
        ):
            continue
        if "@" in s:
            local = s.split("@")[0]
            vpas.append(re.sub(r"\d+$", "", local) if not local.isdigit() else local)
            continue
        names.append(s)
    # a segment that is only a bank is the beneficiary-bank suffix: drop it when a real name exists
    real = [n for n in names if not set(n.split()) <= BANKISH]
    cand = real[0] if real else (names[0] if names and not vpas else (vpas[0] if vpas else None))
    if cand is None:
        return VendorKey(None, None, channel, False)
    toks = _strip_suffix(cand.split())
    key = " ".join(toks)
    if len(key) < 3 or key in STOP_KEYS or set(toks) <= BANKISH:
        return VendorKey(None, None, channel, False)
    # narrow rule: person = UPI P2A, or a VPA-only string whose local part is a phone number
    person = p2a or (
        not real
        and bool(vpas)
        and re.fullmatch(r"\d{10}", vpas[0]) is not None
        and "p2m" not in segs
    )
    return VendorKey(key, key.title(), channel, person)


def is_person_to_person(raw: str | None) -> bool:
    return normalize_vendor(raw).is_person
