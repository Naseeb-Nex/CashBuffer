"""Email transaction parsers package."""
from app.services.email_parsers._utils import (
    extract_sender_address,
    normalize_email_text,
    verify_sender_authentication,
)
from app.services.email_parsers.base import EmailParser, ParsedEmailTransaction
from app.services.email_parsers.registry import (
    PARSERS_BY_KEY,
    get_parser_by_key,
    get_parser_for_sender,
    list_available_parsers,
)

__all__ = [
    "EmailParser",
    "ParsedEmailTransaction",
    "PARSERS_BY_KEY",
    "extract_sender_address",
    "get_parser_by_key",
    "get_parser_for_sender",
    "list_available_parsers",
    "normalize_email_text",
    "verify_sender_authentication",
]
