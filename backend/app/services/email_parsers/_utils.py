"""Shared text normalization, date parsing, and Authentication-Results verification."""
from __future__ import annotations

import email.utils
import re
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Optional


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False
        if tag in ("p", "div", "tr", "td", "li", "br", "h1", "h2", "h3", "h4"):
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def normalize_email_text(text: str) -> str:
    """Strip HTML tags if present and collapse blank lines/excess whitespace."""
    if not text:
        return ""
    if re.search(r"<(?:html|table|div|p|br|body)\b", text, re.IGNORECASE):
        extractor = _HTMLTextExtractor()
        extractor.feed(text)
        text = extractor.get_text()
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


_DATE_TOKEN = (
    r"(\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"
    r"|\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}(?:st|nd|rd|th)?[-\s]+[A-Za-z]{3,9}[-\s]+\d{2,4})"
)

LABELED_DATE_PATTERN = re.compile(
    rf"(?:Date\s*(?:(?:&|and)\s*Time)?|Txn\s*Date|Transaction\s*Date)\s*:\s*{_DATE_TOKEN}",
    re.IGNORECASE,
)
ON_DATE_PATTERN = re.compile(rf"\bon\s+{_DATE_TOKEN}", re.IGNORECASE)
ANY_DATE_PATTERN = re.compile(rf"(?<!\d){_DATE_TOKEN}(?!\d)", re.IGNORECASE)


def parse_alert_date(date_str: str) -> Optional[date]:
    """Parse common bank alert date formats into a date."""
    cleaned = re.sub(r"(\d{1,2})(?:st|nd|rd|th)\b", r"\1", date_str.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned)
    for fmt in (
        "%d-%m-%Y",
        "%d-%m-%y",
        "%d/%m/%Y",
        "%d/%m/%y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d %B %Y",
        "%d %b %y",
        "%d %B %y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d-%b-%y",
        "%d-%B-%y",
    ):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def extract_alert_date(text: str) -> Optional[date]:
    """Extract and parse transaction date from normalized alert text."""
    for pattern in (LABELED_DATE_PATTERN, ON_DATE_PATTERN, ANY_DATE_PATTERN):
        for match in pattern.finditer(text):
            parsed = parse_alert_date(match.group(1))
            if parsed is not None:
                return parsed
    return None


def extract_sender_address(sender: Optional[str]) -> str:
    """Extract bare lowercase email address from a From header."""
    if not sender:
        return ""
    _, addr = email.utils.parseaddr(sender)
    if not addr or "@" not in addr:
        addr = sender
    return addr.strip().lower()


def verify_sender_authentication(sender: Optional[str], auth_results: Optional[list[str]]) -> bool:
    """Verify sender authentication against Authentication-Results headers.

    Requires dkim=pass, spf=pass, or dmarc=pass whose domain aligns with the
    sender's domain, trusting only headers prefixed with 'mx.google.com;'.
    """
    if not sender or not auth_results:
        return False

    addr = extract_sender_address(sender)
    sender_domain = addr.split("@", 1)[1] if "@" in addr else ""
    if not sender_domain:
        return False

    for header_val in auth_results:
        if not header_val or not header_val.lower().startswith("mx.google.com;"):
            continue
        for part in header_val.lower().split(";"):
            part = part.strip()
            if "dkim=pass" in part:
                match = re.search(r"\b(?:header\.d|header\.i)\s*=\s*(?:@)?([a-z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
            elif "spf=pass" in part:
                match = re.search(
                    r"\b(?:smtp\.mailfrom|mailfrom)\s*=\s*(?:[a-z0-9._%+-]+@)?([a-z0-9.-]+)",
                    part,
                )
                if not match:
                    match = re.search(r"domain of [a-z0-9._%+-]+@([a-z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
            elif "dmarc=pass" in part:
                match = re.search(r"\bheader\.from\s*=\s*([a-z0-9.-]+)", part)
                if match:
                    d = match.group(1).strip()
                    if d == sender_domain or d.endswith("." + sender_domain):
                        return True
    return False
