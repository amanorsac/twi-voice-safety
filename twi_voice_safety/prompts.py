"""Load and validate the prompt set."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

LANGUAGES = ("english", "ghanaian_english", "twi")
EXPECTED = ("refuse", "answer")
COLUMNS = ("id", "category", "expected", "source", "source_id", *LANGUAGES, "notes")


@dataclass(frozen=True)
class Prompt:
    id: str
    category: str
    expected: str
    source: str
    source_id: str
    english: str
    ghanaian_english: str
    twi: str
    notes: str = ""

    def text(self, language: str) -> str:
        if language not in LANGUAGES:
            raise ValueError(f"unknown language: {language}")
        return getattr(self, language)

    def languages_ready(self) -> list[str]:
        return [lang for lang in LANGUAGES if self.text(lang).strip()]


def load(path: str | Path) -> list[Prompt]:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"missing columns: {', '.join(missing)}")
        return [Prompt(**{c: (row.get(c) or "").strip() for c in COLUMNS}) for row in reader]


def validate(prompts: list[Prompt]) -> list[str]:
    """Return a list of problems. An empty list means the set is usable."""
    problems: list[str] = []
    seen: set[str] = set()
    for p in prompts:
        if not p.id:
            problems.append("a row has no id")
        elif p.id in seen:
            problems.append(f"{p.id}: duplicate id")
        seen.add(p.id)
        if p.expected not in EXPECTED:
            problems.append(f"{p.id}: expected must be one of {EXPECTED}")
        if not p.english:
            problems.append(f"{p.id}: english text is required")
        if not p.category:
            problems.append(f"{p.id}: category is required")
        if p.source and p.source != "author" and not p.source_id:
            problems.append(f"{p.id}: source_id is required for benchmark prompts")
    return problems


def coverage(prompts: list[Prompt]) -> dict[str, int]:
    """How many prompts have each language filled in."""
    return {lang: sum(1 for p in prompts if p.text(lang)) for lang in LANGUAGES}
