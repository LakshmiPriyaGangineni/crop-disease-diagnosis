import json
from pathlib import Path
from functools import lru_cache

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
LANGUAGES = {item["code"]: item for item in json.loads(
    (FRONTEND / "languages.json").read_text(encoding="utf-8")
)}


def normalize_language(value):
    code = str(value).strip().lower().split("-")[0]
    return code if code in LANGUAGES else "en"


@lru_cache(maxsize=len(LANGUAGES))
def localized_text(language, section, key):
    code = normalize_language(language)
    catalog = FRONTEND / "locales" / f"{code}.json"
    return json.loads(catalog.read_text(encoding="utf-8"))[section][key]


# IndicTrans2 target codes. The English source is always eng_Latn.
TARGETS = {
    "as": "asm_Beng", "bn": "ben_Beng", "brx": "brx_Deva", "doi": "doi_Deva",
    "gu": "guj_Gujr", "hi": "hin_Deva", "kn": "kan_Knda", "ks": "kas_Arab",
    "kok": "gom_Deva", "mai": "mai_Deva", "ml": "mal_Mlym", "mni": "mni_Mtei",
    "mr": "mar_Deva", "ne": "npi_Deva", "or": "ory_Orya", "pa": "pan_Guru",
    "sa": "san_Deva", "sat": "sat_Olck", "sd": "snd_Arab", "ta": "tam_Taml",
    "te": "tel_Telu", "ur": "urd_Arab",
}


@lru_cache(maxsize=1)
def translator(directory):
    from bhashantar.engine import Translator
    return Translator(directory, threads=1, beam_size=2)


def translate_answer(answer, language, directory):
    """Translate short English sentences when using an English-only generator."""
    import re
    import textwrap
    lines = re.sub(r"[*#_]+", "", answer).splitlines()
    sentences = [
        chunk for line in lines for sentence in re.split(r"(?<=[.!?])\s+", line.strip())
        for chunk in textwrap.wrap(sentence, width=380)
    ]
    translated = translator(directory).translate(sentences, tgt=TARGETS[language])
    if not translated or not all(part.strip() for part in translated):
        raise ValueError("Translation failed")
    return "\n".join(translated)
