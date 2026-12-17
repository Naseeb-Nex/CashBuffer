"""Parser registry mapping sender addresses/domains and parser keys to parsers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.services.email_parsers._utils import extract_sender_address
from app.services.email_parsers.base import EmailParser
from app.services.email_parsers.indian_bank import (
    AxisBankParser,
    FederalBankParser,
    GenericAlertParser,
)


@dataclass(frozen=True)
class ParserEntry:
    key: str
    label: str
    default_senders: tuple[str, ...]
    parser: EmailParser


PARSERS_BY_KEY: dict[str, ParserEntry] = {
    "generic": ParserEntry(
        key="generic",
        label="Generic Bank Alert",
        default_senders=(),
        parser=GenericAlertParser(),
    ),
    "axis_bank": ParserEntry(
        key="axis_bank",
        label="Axis Bank",
        default_senders=("alerts@axis.bank.in", "axis.bank.in", "axisbank.com"),
        parser=AxisBankParser(),
    ),
    "federal_bank": ParserEntry(
        key="federal_bank",
        label="Federal Bank",
        default_senders=("fedmail@cx.federal.bank.in", "cx.federal.bank.in"),
        parser=FederalBankParser(),
    ),
}

PARSER_REGISTRY: dict[str, EmailParser] = {
    sender: entry.parser
    for entry in PARSERS_BY_KEY.values()
    for sender in entry.default_senders
}


def list_available_parsers() -> list[dict]:
    """Return available parser keys, labels, and default senders."""
    return [
        {
            "key": entry.key,
            "label": entry.label,
            "default_senders": list(entry.default_senders),
        }
        for entry in PARSERS_BY_KEY.values()
    ]


def get_parser_by_key(parser_key: Optional[str]) -> Optional[EmailParser]:
    """Retrieve parser instance by its stable key."""
    if not parser_key:
        return None
    entry = PARSERS_BY_KEY.get(parser_key.strip())
    return entry.parser if entry else None


def get_parser_for_sender(sender: Optional[str]) -> Optional[EmailParser]:
    """Retrieve parser for sender email address or domain, falling back to generic."""
    if not sender:
        return None
    addr_lower = extract_sender_address(sender)
    domain = addr_lower.split("@", 1)[1] if "@" in addr_lower else ""

    if addr_lower in PARSER_REGISTRY:
        return PARSER_REGISTRY[addr_lower]

    for key, parser in PARSER_REGISTRY.items():
        if "@" not in key and (domain == key or domain.endswith("." + key)):
            return parser

    return PARSERS_BY_KEY["generic"].parser
