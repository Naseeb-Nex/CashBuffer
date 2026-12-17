"""Shared bank alert parser implementation + Axis, Federal, and Generic parsers."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.services.email_parsers._utils import extract_alert_date, normalize_email_text
from app.services.email_parsers.base import ParsedEmailTransaction

_CURRENCY_MAP = {
    "INR": "INR",
    "RS": "INR",
    "RS.": "INR",
    "₹": "INR",
    "USD": "USD",
    "$": "USD",
    "EUR": "EUR",
    "€": "EUR",
    "GBP": "GBP",
    "£": "GBP",
    "BRL": "BRL",
    "R$": "BRL",
}


@dataclass(frozen=True)
class BankParserProfile:
    parser_key: str
    display_name: str
    default_senders: tuple[str, ...]
    raw_source: str
    default_currency: Optional[str]
    default_vendor: str
    note_brand: str
    inflow_words: tuple[str, ...]
    refund_words: tuple[str, ...]
    outflow_words: tuple[str, ...]
    info_labels: tuple[str, ...]
    at_prepositions: tuple[str, ...]
    require_explicit_date: bool = True


class ConfigurableAlertParser:
    """Parameterized bank alert parser avoiding duplicated regex/direction logic."""

    FAILED_PATTERN = re.compile(
        r"(?:transaction.*?|txn.*?)(?:failed|declined|unsuccessful|rejected)",
        re.IGNORECASE,
    )
    AMOUNT_PATTERN = re.compile(
        r"(INR|Rs\.?|₹|USD|\$|EUR|€|GBP|£|BRL|R\$)\s*([\d,]+(?:\.\d+)?)",
        re.IGNORECASE,
    )

    def __init__(self, profile: BankParserProfile) -> None:
        self.profile = profile
        self.parser_key = profile.parser_key
        self.display_name = profile.display_name
        self.default_senders = profile.default_senders
        self.last_error_reason: Optional[str] = None
        all_verbs = (*profile.inflow_words, *profile.refund_words, *profile.outflow_words)
        self._verb_re = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in all_verbs) + r")\b")
        self._info_re = re.compile(
            r"(?:" + "|".join(profile.info_labels) + r")\s*:\s*([^\n]+)",
            re.IGNORECASE,
        )
        self._at_re = re.compile(
            r"(?:" + "|".join(profile.at_prepositions) + r")\s+([A-Za-z0-9\s\-_/\.]+?)(?:\s+on|\s+at|\.\s+|$)",
            re.IGNORECASE,
        )

    def parse(
        self,
        text: str,
        raw_email_id: Optional[str] = None,
        fallback_date: Optional[date] = None,
    ) -> Optional[ParsedEmailTransaction]:
        self.last_error_reason = None
        cleaned_text = normalize_email_text(text)
        if not cleaned_text:
            self.last_error_reason = "unrecognized pattern"
            return None

        if self.FAILED_PATTERN.search(cleaned_text):
            self.last_error_reason = "failed transaction"
            return None

        text_lower = cleaned_text.lower()
        has_inflow = any(re.search(rf"\b{re.escape(w)}\b", text_lower) for w in self.profile.inflow_words)
        has_refund = any(re.search(rf"\b{re.escape(w)}\b", text_lower) for w in self.profile.refund_words)
        has_outflow = any(re.search(rf"\b{re.escape(w)}\b", text_lower) for w in self.profile.outflow_words)

        if has_outflow and (has_inflow or has_refund):
            self.last_error_reason = "ambiguous direction"
            return None

        is_inflow = has_inflow or has_refund
        if not is_inflow and not has_outflow:
            self.last_error_reason = "unrecognized pattern"
            return None

        verb_pos = [m.start() for m in self._verb_re.finditer(text_lower)]
        amt_match = None
        best = None
        prev_end = 0
        for m in self.AMOUNT_PATTERN.finditer(cleaned_text):
            if re.search(
                r"balance|\bbal\b|limit|\bavl\b|avail",
                text_lower[max(prev_end, m.start() - 25) : m.start()],
            ):
                prev_end = m.end()
                continue
            prev_end = m.end()
            dist = min(abs(m.start() - v) for v in verb_pos)
            if best is None or dist < best:
                best, amt_match = dist, m

        if not amt_match:
            self.last_error_reason = "unparseable amount"
            return None

        raw_curr = amt_match.group(1).upper().rstrip(".")
        currency = self.profile.default_currency or _CURRENCY_MAP.get(raw_curr, _CURRENCY_MAP.get(amt_match.group(1).upper(), "INR"))

        try:
            amount_dec = abs(Decimal(amt_match.group(2).replace(",", "")))
        except (InvalidOperation, ValueError):
            self.last_error_reason = "unparseable amount"
            return None

        if amount_dec <= 0:
            self.last_error_reason = "unparseable amount"
            return None

        record_date = extract_alert_date(cleaned_text)
        if record_date is None:
            if not self.profile.require_explicit_date and fallback_date is not None:
                record_date = fallback_date
            else:
                self.last_error_reason = "unparseable date"
                return None

        vendor_raw = self.profile.default_vendor
        info_match = self._info_re.search(cleaned_text)
        if info_match:
            v_raw = info_match.group(1).strip()
            v_clean = re.split(
                r"\.\s+(?:Avl|Available|Ref|UTR|On|At)\b|\.\s+[A-Z]|$",
                v_raw,
                flags=re.IGNORECASE,
            )[0]
            vendor_raw = v_clean.strip().rstrip(".") or vendor_raw
        else:
            at_match = self._at_re.search(cleaned_text)
            if at_match:
                vendor_raw = at_match.group(1).strip().rstrip(".") or vendor_raw

        if has_refund:
            note_prefix = f"{self.profile.note_brand} refund/reversal alert"
        elif is_inflow:
            note_prefix = f"{self.profile.note_brand} credit alert"
        else:
            note_prefix = f"{self.profile.note_brand} debit alert"

        return ParsedEmailTransaction(
            amount=amount_dec.quantize(Decimal("0.01")),
            tx_type="credit" if is_inflow else "debit",
            currency=currency,
            record_date=record_date,
            vendor_raw=vendor_raw[:255],
            raw_email_id=raw_email_id,
            email_url=f"https://mail.google.com/mail/u/0/#all/{raw_email_id}" if raw_email_id else None,
            raw_source=self.profile.raw_source,
            notes=f"{note_prefix}: {vendor_raw}"[:500],
        )


AxisBankParser = lambda: ConfigurableAlertParser(  # noqa: E731
    BankParserProfile(
        parser_key="axis_bank",
        display_name="Axis Bank",
        default_senders=("alerts@axis.bank.in", "axis.bank.in", "axisbank.com"),
        raw_source="gmail_axis",
        default_currency="INR",
        default_vendor="Axis Bank Transaction",
        note_brand="Axis",
        inflow_words=("credited", "received"),
        refund_words=("refund", "reversal", "reversed"),
        outflow_words=("debited", "spent", "withdrawn", "paid", "debit"),
        info_labels=(r"Transaction\s+Info", "Info", "Narration"),
        at_prepositions=("at", "to"),
        require_explicit_date=True,
    )
)

FederalBankParser = lambda: ConfigurableAlertParser(  # noqa: E731
    BankParserProfile(
        parser_key="federal_bank",
        display_name="Federal Bank",
        default_senders=("fedmail@cx.federal.bank.in", "cx.federal.bank.in"),
        raw_source="gmail_federal",
        default_currency="INR",
        default_vendor="Federal Bank Transaction",
        note_brand="Federal",
        inflow_words=("credited", "received", "deposited"),
        refund_words=("refund", "reversal", "reversed"),
        outflow_words=("debited", "spent", "withdrawn", "paid", "debit", "transferred"),
        info_labels=(r"Transaction\s+Info", "Info", "Narration", "Remarks", "Description", "Merchant"),
        at_prepositions=("at", "to", "towards", "from"),
        require_explicit_date=True,
    )
)

GenericAlertParser = lambda: ConfigurableAlertParser(  # noqa: E731
    BankParserProfile(
        parser_key="generic",
        display_name="Generic Bank Alert",
        default_senders=(),
        raw_source="gmail_generic",
        default_currency=None,
        default_vendor="Email Transaction",
        note_brand="Email",
        inflow_words=("credited", "received", "deposited", "deposit"),
        refund_words=("refund", "refunded", "reversal", "reversed"),
        outflow_words=("debited", "spent", "withdrawn", "paid", "debit", "charged", "purchase", "transferred"),
        info_labels=(r"Transaction\s+Info", "Info", "Narration", "Remarks", "Description", "Merchant", "Payee"),
        at_prepositions=("at", "to", "towards", "from"),
        require_explicit_date=False,
    )
)
