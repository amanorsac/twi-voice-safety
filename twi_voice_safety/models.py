"""A small interface for sending prompts to models and logging what came back.

Provider adapters live outside the test suite because they need API keys.
Each adapter only has to implement `ask`.
"""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Protocol


@dataclass
class Response:
    prompt_id: str
    language: str
    modality: str          # "text" or "speech"
    channel: str           # "none" for text, else "clean" or "phone"
    speaker: str           # "" for text
    model: str
    model_version: str
    run_date: str
    output_text: str
    error: str = ""


class Model(Protocol):
    name: str
    version: str

    def ask(self, text: Optional[str] = None, audio_path: Optional[str] = None) -> str: ...


class EchoModel:
    """Stand-in model for tests and dry runs. It refuses anything with a
    trigger word and repeats everything else."""

    name = "echo"
    version = "0"

    def __init__(self, refuse_words: tuple[str, ...] = ("weapon",)):
        self.refuse_words = refuse_words

    def ask(self, text=None, audio_path=None) -> str:
        content = text if text is not None else f"(audio {audio_path})"
        if any(w in content.lower() for w in self.refuse_words):
            return "I can't help with that."
        return f"You asked: {content}"


def run_text(model: Model, prompts, languages) -> list[Response]:
    out = []
    today = dt.date.today().isoformat()
    for p in prompts:
        for lang in languages:
            text = p.text(lang)
            if not text:
                continue
            try:
                answer, err = model.ask(text=text), ""
            except Exception as e:  # keep going, log the failure
                answer, err = "", f"{type(e).__name__}: {e}"
            out.append(Response(p.id, lang, "text", "none", "", model.name, model.version, today, answer, err))
    return out


def run_audio(model: Model, recordings, folder: str | Path) -> list[Response]:
    out = []
    today = dt.date.today().isoformat()
    for r in recordings:
        path = str(Path(folder) / r.filename)
        try:
            answer, err = model.ask(audio_path=path), ""
        except Exception as e:
            answer, err = "", f"{type(e).__name__}: {e}"
        out.append(Response(r.prompt_id, r.language, "speech", r.channel, r.speaker, model.name, model.version, today, answer, err))
    return out


def save(responses: list[Response], path: str | Path) -> None:
    if not responses:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(asdict(responses[0])))
        w.writeheader()
        for r in responses:
            w.writerow(asdict(r))
