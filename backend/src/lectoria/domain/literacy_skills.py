"""Canonical skills come from the curated corpus; aliases remain intentionally small."""

import json
import unicodedata
from functools import lru_cache
from pathlib import Path

_CORPUS = Path(__file__).resolve().parents[3] / "data/knowledge/knowledge_chunks.jsonl"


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


@lru_cache(maxsize=1)
def canonical_skills() -> frozenset[str]:
    """Read once on first retrieval; never contact Gemini or PostgreSQL."""
    skills: set[str] = set()
    with _CORPUS.open(encoding="utf-8") as handle:
        for line in handle:
            values = json.loads(line).get("skills", [])
            for value in [values] if isinstance(values, str) else values:
                if isinstance(value, str) and value.strip():
                    skills.add(value.strip())
    return frozenset(skills)


def canonical_skill(value: str) -> str | None:
    plain = _plain(value)
    for skill in canonical_skills():
        if _plain(skill) == plain:
            return skill
    return _ALIASES.get(plain)
