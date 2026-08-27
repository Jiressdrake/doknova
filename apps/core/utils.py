import unicodedata


def normalize_text(value):
    """Lowercase and strip accents so search can match "Yaoundé" against
    "yaounde" regardless of case or diacritics, without requiring a
    database-specific extension (works identically on SQLite and Postgres)."""
    if not value:
        return ""
    nfkd = unicodedata.normalize("NFKD", value)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()
