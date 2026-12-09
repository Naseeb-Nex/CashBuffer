"""Parser registry mapping email sender domains/addresses to bank alert parsers."""

from __future__ import annotations

import email.utils
from dataclasses import dataclass

from apps.ingress.src.domain.interfaces import AlertParser
from apps.ingress.src.infrastructure.gmail.parsers.axis_bank import AxisBankParser
from apps.ingress.src.infrastructure.gmail.parsers.federal_bank import FederalBankParser


@dataclass(frozen=True)
class ParserEntry:
    key: str
    label: str
    parser: AlertParser


PARSERS_BY_KEY: dict[str, ParserEntry] = {
    "axis_bank": ParserEntry(key="axis_bank", label="Axis Bank", parser=AxisBankParser()),
    "federal_bank": ParserEntry(key="federal_bank", label="Federal Bank", parser=FederalBankParser()),
}

PARSER_REGISTRY: dict[str, AlertParser] = {
    "alerts@axis.bank.in": PARSERS_BY_KEY["axis_bank"].parser,
    "axis.bank.in": PARSERS_BY_KEY["axis_bank"].parser,
    "axisbank.com": PARSERS_BY_KEY["axis_bank"].parser,
    "fedmail@cx.federal.bank.in": PARSERS_BY_KEY["federal_bank"].parser,
    "cx.federal.bank.in": PARSERS_BY_KEY["federal_bank"].parser,
}


def list_available_parsers() -> list[dict[str, str]]:
    """Return available parser keys and human-readable labels."""
    return [{"key": entry.key, "label": entry.label} for entry in PARSERS_BY_KEY.values()]


def get_parser_by_key(parser_key: str | None) -> AlertParser | None:
    """Retrieve parser instance by its stable key."""
    if not parser_key:
        return None
    entry = PARSERS_BY_KEY.get(parser_key.strip())
    return entry.parser if entry else None

def verify_sender_authentication(sender: str | None, auth_results: list[str] | None) -> bool:
    """Verify sender authentication against Authentication-Results / Received-SPF headers.

    Requires dkim=pass or spf=pass whose domain strictly aligns with the sender's domain
    (d == sender_domain or d.endswith("." + sender_domain)).
    Only trusts headers prefixed with 'mx.google.com;'.
    """
    if not sender or not auth_results:
        return False

    _, addr = email.utils.parseaddr(sender)
    if not addr or "@" not in addr:
        addr = sender
    sender_domain = addr.lower().split("@", 1)[1] if "@" in addr.lower() else ""
    if not sender_domain:
        return False

    import re
    for header_val in auth_results:
        if not header_val or not header_val.lower().startswith("mx.google.com;"):
            continue
        
        # Parse per ';'-separated mechanism
        parts = header_val.lower().split(";")
        for part in parts:
            part = part.strip()
            
            if "dkim=pass" in part:
                # header.d=X or header.i=@X
                match = re.search(r"\b(?:header\.d|header\.i)\s*=\s*(?:@)?([a-zA-Z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
            elif "spf=pass" in part:
                # smtp.mailfrom=user@X or X
                match = re.search(r"\b(?:smtp\.mailfrom|mailfrom)\s*=\s*(?:[a-zA-Z0-9._%+-]+@)?([a-zA-Z0-9.-]+)", part)
                if not match:
                    # check for bare domain in spf=pass (google.com: domain of ... designates ...)
                    match = re.search(r"domain of [a-zA-Z0-9._%+-]+@([a-zA-Z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
            elif "dmarc=pass" in part:
                # header.from=X
                match = re.search(r"\bheader\.from\s*=\s*([a-zA-Z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
    return False

def get_parser_for_sender(sender: str | None) -> AlertParser | None:
    """Retrieve appropriate parser for given sender email address or domain, handling display names safely."""
    if not sender:
        return None

    # Parse real email address using email.utils.parseaddr
    _, addr = email.utils.parseaddr(sender)
    if not addr or "@" not in addr:
        addr = sender

    addr_lower = addr.lower().strip()
    domain = addr_lower.split("@", 1)[1] if "@" in addr_lower else ""

    # 1. Exact address match
    if addr_lower in PARSER_REGISTRY:
        return PARSER_REGISTRY[addr_lower]

    # 2. Exact domain or valid subdomain match (domain == key or domain.endswith("." + key))
    for key, parser in PARSER_REGISTRY.items():
        if "@" not in key:
            # Domain entry
            if domain == key or domain.endswith("." + key):
                return parser
        else:
            if addr_lower == key:
                return parser

    return None
