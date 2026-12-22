"""Site content, one module per language.

`en.py` is the reference structure; every other language must provide the
same keys. To add a language: create `<code>.py` exposing `CONTENT`, then
register it in LANGUAGES below.
"""
from . import en, tr

DEFAULT_LANG = "en"

# Order here is the order of the language switcher.
LANGUAGES = {
    "tr": {"label": "TR", "name": "Türkçe", "locale": "tr_TR", "content": tr.CONTENT},
    "en": {"label": "EN", "name": "English", "locale": "en_US", "content": en.CONTENT},
}

# Language-independent data.
COMMON = {
    "name": "Mechasoft",
    "year": 2026,
    "contact_info": {
        "email": "info@mechasofttech.com",
        "phone": "+90 538 521 48 15",
        "locations": [
            "Başiskele, Kocaeli",
            "ÇAKÜ Teknokent, Çankırı",
        ],
    },
}


def is_supported(lang: str) -> bool:
    return lang in LANGUAGES


def get_site(lang: str) -> dict:
    """Merged content for `lang`, plus language metadata for templates."""
    return {
        **COMMON,
        **LANGUAGES[lang]["content"],
        "lang": lang,
        "locale": LANGUAGES[lang]["locale"],
        "languages": [
            {"code": code, "label": meta["label"], "name": meta["name"]}
            for code, meta in LANGUAGES.items()
        ],
    }
