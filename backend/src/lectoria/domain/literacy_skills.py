"""Small alias map for skills actually present in the curated corpus."""

import unicodedata

CANONICAL_SKILLS = frozenset(
    {
        "ortografía", "decodificación", "fluidez", "fluidez lectora",
        "lectura oral", "conciencia fonológica", "conciencia fonémica",
        "grafema-fonema", "morfología", "sintaxis", "dictado",
        "reconocimiento de palabras", "lectura de palabras",
    }
)


def _plain(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", value.strip().casefold())
        if not unicodedata.combining(char)
    )


_ALIASES = {
    "ortografia espanola": "ortografía",
    "escritura": "ortografía",
    "escritura de palabras": "ortografía",
    "errores ortograficos": "ortografía",
    "omision de letras": "ortografía",
    "omisiones de letras": "ortografía",
    "fluidez en lectura oral": "fluidez",
    "lectura fluida": "fluidez",
    "fonologia": "conciencia fonológica",
}


def canonical_skill(value: str) -> str | None:
    plain = _plain(value)
    for skill in CANONICAL_SKILLS:
        if _plain(skill) == plain:
            return skill
    return _ALIASES.get(plain)
