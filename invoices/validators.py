import re
from django.core.exceptions import ValidationError

GST_STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana",
    "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram",
    "16": "Tripura", "17": "Meghalaya", "18": "Assam",
    "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
    "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra",
    "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman & Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh",
}

GSTIN_REGEX = re.compile(
    r"^(?P<state>[0-9]{2})(?P<pan>[A-Z]{5}[0-9]{4}[A-Z]{1})(?P<entity>[1-9A-Z]{1})Z(?P<checksum>[0-9A-Z]{1})$"
)


def validate_gstin(value):
    if not value:
        return
    gstin = value.strip().upper()
    if len(gstin) != 15:
        raise ValidationError(f"GSTIN must be exactly 15 characters long (currently {len(gstin)} characters).")

    match = GSTIN_REGEX.match(gstin)
    if not match:
        raise ValidationError(
            "Invalid GSTIN format. Expected: 2-digit State Code + 10-character PAN + Entity Code + Z + Checksum."
        )

    state_code = match.group("state")
    if state_code not in GST_STATE_CODES:
        raise ValidationError(f"Invalid GST State Code '{state_code}'.")


def classify_hsn_sac(code):
    clean_code = str(code).strip()
    if not clean_code.isdigit():
        raise ValidationError("HSN/SAC code must contain digits only.")

    if clean_code.startswith("99"):
        if len(clean_code) != 6:
            raise ValidationError("Service SAC codes starting with '99' must be exactly 6 digits.")
        return "SAC"
    else:
        if len(clean_code) not in (4, 6, 8):
            raise ValidationError("Goods HSN codes must be 4, 6, or 8 digits long.")
        return "HSN"