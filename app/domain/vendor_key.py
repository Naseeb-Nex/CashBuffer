import unicodedata
import re

def is_person_to_person(raw: str) -> bool:
    """Helper to detect P2P."""
    lower = raw.lower()
    return any(p in lower for p in ["upi/", "p2p", "transfer to"])

def normalize_vendor(raw: str) -> str | None:
    if not raw:
        return None
    
    # NFKC + casefold
    val = unicodedata.normalize('NFKC', raw).casefold()
    
    # Split on separators and spaces
    tokens = re.split(r'[/|\- ]', val)
    
    # Token filter
    to_drop = {
        "upi", "p2m", "p2a", "imps", "neft", "rtgs", "pos", "ecom", "ach", "nach", "atm", "pur", "dr", "cr",
        "hdfc", "axis", "ybl", "ibl", "paytm", "okaxis", "pvt", "ltd", "limited", "india", "bank", "transfer"
    }
    
    final_tokens = []
    for t in tokens:
        t = t.strip()
        if not t or t in to_drop:
            continue
            
        # Drop digit-only and refs >= 6 digits
        if re.match(r'^\d{6,}$', t):
            continue
            
        # VPA handle cleanup
        if "@" in t:
            t = t.split("@")[0]
            t = re.sub(r'\d+$', '', t)
        
        if t:
            final_tokens.append(t)
            
    if not final_tokens:
        return None
        
    return " ".join(final_tokens)
