"""Base types and protocol for email transaction parsers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal, Optional, Protocol


@dataclass(frozen=True)
class ParsedEmailTransaction:
    amount: Decimal
    tx_type: Literal["debit", "credit"]
    currency: str
    record_date: date
    vendor_raw: str
    raw_email_id: Optional[str] = None
    email_url: Optional[str] = None
    raw_source: str = "gmail"
    notes: str = ""


class EmailParser(Protocol):
    parser_key: str
    display_name: str
    default_senders: tuple[str, ...]
    last_error_reason: Optional[str]

    def parse(
        self,
        text: str,
        raw_email_id: Optional[str] = None,
        fallback_date: Optional[date] = None,
    ) -> Optional[ParsedEmailTransaction]:
        ...
