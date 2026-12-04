"""Axis Bank email alert parser."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from datetime import date, datetime

from apps.ingress.src.domain.interfaces import AlertParser
from apps.ingress.src.domain.models import ParsedAlert

class AxisBankParser(AlertParser):
    """Parses Axis bank alert emails."""

    def __init__(self) -> None:
        self.last_error_reason: str | None = None

    FAILED_PATTERN = re.compile(
        r"(?:transaction.*?|txn.*?)(?:failed|declined|unsuccessful|rejected)",
        re.IGNORECASE,
    )

    AMOUNT_PATTERN = re.compile(
        r"(?:INR|Rs\.?|₹)\s*([\d,]+(?:\.\d+)?)",
        re.IGNORECASE,
    )

    DATE_ON_PATTERN = re.compile(
        r"\bon\s+(\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{2,4})",
        re.IGNORECASE,
    )

    def _parse_date(self, date_str: str) -> date | None:
        date_str = date_str.strip()
        for fmt in (
            "%d-%m-%Y", "%d-%m-%y",
            "%d/%m/%Y", "%d/%m/%y",
            "%Y-%m-%d",
            "%d %b %Y", "%d %B %Y",
            "%d %b %y", "%d %B %y",
        ):
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        return None

    def parse(self, text: str, raw_email_id: str | None = None) -> ParsedAlert | None:
        self.last_error_reason = None
        if not text or not text.strip():
            self.last_error_reason = "unrecognized pattern"
            return None

        if self.FAILED_PATTERN.search(text):
            self.last_error_reason = "failed transaction"
            return None

        text_lower = text.lower()

        inflow_words = ["credited", "received"]
        refund_words = ["refund", "reversal", "reversed"]
        outflow_words = ["debited", "spent", "withdrawn", "paid", "debit"]

        has_inflow_verb = any(re.search(rf"\b{w}\b", text_lower) for w in inflow_words)
        has_refund_verb = any(re.search(rf"\b{w}\b", text_lower) for w in refund_words)
        has_outflow_verb = any(re.search(rf"\b{w}\b", text_lower) for w in outflow_words)

        if has_outflow_verb and (has_inflow_verb or has_refund_verb):
            self.last_error_reason = "ambiguous direction"
            return None

        is_inflow = has_inflow_verb or has_refund_verb
        is_outflow = has_outflow_verb

        if not is_inflow and not is_outflow:
            self.last_error_reason = "unrecognized pattern"
            return None

        # Pick the amount nearest a direction verb; skip balance/limit amounts.
        verb_pos = [m.start() for m in re.finditer(
            r"\b(?:credited|received|refund|reversal|reversed|debited|spent|withdrawn|paid|debit)\b", text_lower)]
        amt_match = None
        best = None
        prev_end = 0
        for m in self.AMOUNT_PATTERN.finditer(text):
            if re.search(r"balance|\bbal\b|limit|\bavl\b|avail", text_lower[max(prev_end, m.start() - 25):m.start()]):
                prev_end = m.end()
                continue
            prev_end = m.end()
            dist = min(abs(m.start() - v) for v in verb_pos)
            if best is None or dist < best:
                best, amt_match = dist, m
        if not amt_match:
            self.last_error_reason = "unparseable amount"
            return None

        try:
            amount_dec = Decimal(amt_match.group(1).replace(",", ""))
        except (InvalidOperation, ValueError):
            self.last_error_reason = "unparseable amount"
            return None

        date_match = self.DATE_ON_PATTERN.search(text)
        if not date_match:
            self.last_error_reason = "unparseable date"
            return None

        record_date = self._parse_date(date_match.group(1))
        if record_date is None:
            self.last_error_reason = "unparseable date"
            return None

        vendor_raw = "Axis Bank Transaction"
        info_match = re.search(r"(?:Info:|narration:)\s*([^\n]+)", text, re.IGNORECASE)
        if info_match:
            v_raw = info_match.group(1).strip()
            v_clean = re.split(r"\.\s+(?:Avl|Available|Ref|UTR|On|At)\b|\.\s+[A-Z]|$", v_raw, flags=re.IGNORECASE)[0]
            vendor_raw = v_clean.strip().rstrip(".")
        else:
            at_match = re.search(r"(?:at|to)\s+([A-Za-z0-9\s\-_/\.]+?)(?:\s+on|\s+at|\.\s+|$)", text, re.IGNORECASE)
            if at_match:
                vendor_raw = at_match.group(1).strip().rstrip(".")

        final_amount = float(amount_dec) if is_inflow else -abs(float(amount_dec))
        note_prefix = "Axis refund/reversal alert" if ("refund" in text_lower or "reversal" in text_lower) else ("Axis credit alert" if is_inflow else "Axis debit alert")
        notes = f"{note_prefix}: {vendor_raw}"

        return ParsedAlert(
            amount=final_amount,
            currency="INR",
            is_inflow=is_inflow,
            record_date=record_date,
            vendor_raw=vendor_raw,
            raw_email_id=raw_email_id,
            email_url=f"https://mail.google.com/mail/u/0/#all/{raw_email_id}" if raw_email_id else None,
            raw_source="gmail_axis",
            notes=notes,
        )
