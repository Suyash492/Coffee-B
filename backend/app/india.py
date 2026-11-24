"""India-specific reference data and validators: states, phone numbers, GSTIN."""
import re
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")

# GST state codes, used for "place of supply" on invoices.
STATES = {
    "Jammu and Kashmir": "01", "Himachal Pradesh": "02", "Punjab": "03", "Chandigarh": "04",
    "Uttarakhand": "05", "Haryana": "06", "Delhi": "07", "Rajasthan": "08", "Uttar Pradesh": "09",
    "Bihar": "10", "Sikkim": "11", "Arunachal Pradesh": "12", "Nagaland": "13", "Manipur": "14",
    "Mizoram": "15", "Tripura": "16", "Meghalaya": "17", "Assam": "18", "West Bengal": "19",
    "Jharkhand": "20", "Odisha": "21", "Chhattisgarh": "22", "Madhya Pradesh": "23", "Gujarat": "24",
    "Dadra and Nagar Haveli and Daman and Diu": "26", "Maharashtra": "27", "Karnataka": "29",
    "Goa": "30", "Lakshadweep": "31", "Kerala": "32", "Tamil Nadu": "33", "Puducherry": "34",
    "Andaman and Nicobar Islands": "35", "Telangana": "36", "Andhra Pradesh": "37", "Ladakh": "38",
}

# Spellings used by India Post and older records, mapped to the names above.
_STATE_ALIASES = {
    "jammu & kashmir": "Jammu and Kashmir",
    "andaman & nicobar islands": "Andaman and Nicobar Islands",
    "dadra & nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra and nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "the dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "pondicherry": "Puducherry",
    "orissa": "Odisha",
    "chattisgarh": "Chhattisgarh",
    "new delhi": "Delhi",
    "nct of delhi": "Delhi",
}
_STATE_LOOKUP = {name.lower(): name for name in STATES}


def normalise_state(name: str | None) -> str | None:
    if not name:
        return None
    key = " ".join(name.strip().lower().split())
    return _STATE_LOOKUP.get(key) or _STATE_ALIASES.get(key) or _STATE_LOOKUP.get(key.replace("&", "and"))


def state_code(name: str | None) -> str | None:
    state = normalise_state(name)
    return STATES.get(state) if state else None


_PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def normalise_phone(raw: str) -> str | None:
    """Return a 10-digit Indian mobile number, or None if invalid. Accepts +91 / 91 / 0 prefixes."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if _PHONE_RE.match(digits) else None


_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def valid_gstin(raw: str) -> bool:
    """Format and checksum validation for a 15-character GSTIN."""
    gstin = (raw or "").strip().upper()
    if not _GSTIN_RE.match(gstin) or gstin[:2] not in STATES.values():
        return False
    total = 0
    for index, char in enumerate(gstin[:14]):
        product = _GSTIN_CHARS.index(char) * (2 if index % 2 else 1)
        total += product // 36 + product % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36] == gstin[14]


_PINCODE_RE = re.compile(r"^[1-8]\d{5}$")


def valid_pincode(raw: str) -> bool:
    return bool(_PINCODE_RE.match(raw or ""))
