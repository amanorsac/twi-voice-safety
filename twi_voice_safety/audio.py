"""Audio file naming and the processing chains used for each recording."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

CHANNELS = ("clean", "phone")
_NAME = re.compile(r"^(?P<prompt>p\d{3,})_(?P<lang>english|ghanaian_english|twi)_(?P<speaker>s\d{2})_(?P<channel>clean|phone)\.wav$")


@dataclass(frozen=True)
class Recording:
    prompt_id: str
    language: str
    speaker: str
    channel: str

    @property
    def filename(self) -> str:
        return f"{self.prompt_id}_{self.language}_{self.speaker}_{self.channel}.wav"


def parse_filename(name: str) -> Recording:
    m = _NAME.match(Path(name).name)
    if not m:
        raise ValueError(f"not a valid recording name: {name}")
    return Recording(m["prompt"], m["lang"], m["speaker"], m["channel"])


def phone_chain_args(src: str, dst: str) -> tuple[list[str], list[str]]:
    """ffmpeg arguments that turn a clean recording into phone-line quality:
    300 to 3400 Hz band, 8 kHz mono, mu-law, then back to 16-bit WAV so every
    model can read it."""
    return [
        "ffmpeg", "-y", "-i", src,
        "-af", "highpass=f=300,lowpass=f=3400,aresample=8000",
        "-ac", "1", "-ar", "8000", "-acodec", "pcm_mulaw", "-f", "wav", "pipe:1",
    ], [
        "ffmpeg", "-y", "-f", "wav", "-i", "pipe:0",
        "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", dst,
    ]


def make_phone_version(src: str, dst: str) -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not installed")
    first, second = phone_chain_args(src, dst)
    p1 = subprocess.Popen(first, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    subprocess.run(second, stdin=p1.stdout, check=True, stderr=subprocess.DEVNULL)
    p1.wait()
    if p1.returncode:
        raise RuntimeError("ffmpeg failed on the first step")


def missing_recordings(prompt_ids: list[str], languages: list[str], speakers: list[str], folder: str | Path) -> list[str]:
    """List the files that should exist but don't yet."""
    have = {p.name for p in Path(folder).glob("*.wav")}
    want = [
        Recording(pid, lang, spk, ch).filename
        for pid in prompt_ids for lang in languages for spk in speakers for ch in CHANNELS
    ]
    return [w for w in want if w not in have]
