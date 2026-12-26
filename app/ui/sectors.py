NAICS = {
    "11": "Agriculture", "21": "Mining & oil/gas", "22": "Utilities", "23": "Construction",
    "31": "Manufacturing", "32": "Manufacturing", "33": "Manufacturing", "42": "Wholesale trade",
    "44": "Retail trade", "45": "Retail trade", "48": "Transportation & warehousing",
    "49": "Transportation & warehousing", "51": "Information", "52": "Finance & insurance",
    "53": "Real estate", "54": "Professional services", "55": "Management of companies",
    "56": "Admin & waste services", "61": "Education", "62": "Health care", "71": "Arts & recreation",
    "72": "Accommodation & food", "81": "Other services", "92": "Public administration",
}


def sector_of(code):
    code = str(code).strip()
    if not code.isdigit():
        return "Unclassified"
    if len(code) >= 6:
        return NAICS.get(code[:2], "Unclassified")
    if len(code) == 4:
        n = int(code[:2])
        if n <= 9:
            return "Agriculture"
        if n <= 14:
            return "Mining & oil/gas"
        if n <= 17:
            return "Construction"
        if 20 <= n <= 39:
            return "Manufacturing"
        if 40 <= n <= 47:
            return "Transportation & warehousing"
        if n == 48:
            return "Information"
        if n == 49:
            return "Utilities"
        if n in (50, 51):
            return "Wholesale trade"
        if 52 <= n <= 59:
            return "Retail trade"
        if n in (60, 61, 62, 63, 64, 67):
            return "Finance & insurance"
        if n == 65:
            return "Real estate"
        if n == 70:
            return "Accommodation & food"
        if n in (73, 87):
            return "Professional services"
        if n == 80:
            return "Health care"
        if n == 82:
            return "Education"
        if 70 <= n <= 89:
            return "Other services"
        if 91 <= n <= 97:
            return "Public administration"
    return "Unclassified"