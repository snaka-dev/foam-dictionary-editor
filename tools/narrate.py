#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Give the demo movies a spoken sound track, from their caption files.

    # narrated copies of one movie, English and Japanese:
    python3 tools/narrate.py floatingBody-related-cases

    # every movie in docs/demo/, English only:
    python3 tools/narrate.py --all --lang en

    # how long each caption takes to say, for a retake paced to the voice:
    python3 tools/narrate.py multiRegion-five-meshes-one-case --durations /tmp/need.json
    DISPLAY=:1 python3 tools/demo_driver.py multiRegion-five-meshes-one-case \\
        --record --narration /tmp/need.json

`tools/demo_driver.py` writes `docs/demo/<scene>.mp4` and its `.srt`, and
`tools/make_ja_srt.py` the `.ja.srt`. This reads a movie and one caption file,
has a speech engine say each caption, and writes `<scene>.mp4` (English) or
`<scene>.ja.mp4` under `docs/demo/narrated/`, each with a caption file timed
to it. The captions are the script, so there is no second text to keep in step.

A caption starts being spoken when it appears. Where saying it takes longer
than the caption stays on screen, that stretch of the picture is slowed down
until the two end together -- which is a repair, and looks like one past about
twice the length. The better cure is the second form above: `--durations`
writes the time each caption needs, and the driver's `--narration` holds every
scene that long, so the retake needs no stretching at all.

The engines are not part of this repository and are found through the
environment:

    NARRATE_PIPER        the Piper command (default: piper)
    NARRATE_PIPER_VOICE  the English voice, a Piper .onnx file
    VOICEVOX_URL         a running VOICEVOX engine (default: the Nemo engine's
                         http://127.0.0.1:50121)

English is Piper's `en_US-norman-medium`, whose recordings are in the public
domain. Japanese is VOICEVOX Nemo, whose terms ask for the credit "VOICEVOX
Nemo" wherever the audio is published: the Japanese movie ends on a card
saying so, and the credit belongs in the movie's description as well. A voice
is chosen by its terms before its sound -- see docs/DEMO_SCRIPTS.md.

Speech is cached under the output folder by voice, pace and text, so a re-run
after a retake says nothing twice and needs no engine for unchanged captions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "docs" / "demo"
DEFAULT_OUT = DEMO_DIR / "narrated"
READINGS_JA = ROOT / "tools" / "narration_readings_ja.tsv"

# Silence kept after each caption's speech before the next one may start.
PAD_SECONDS = 0.45
# The card a credited voice ends on.
CREDIT_SECONDS = 3.0
CREDIT_FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
FPS = 30


@dataclass(frozen=True)
class Voice:
    """One language's narrator."""

    lang: str
    engine: str  # "piper" or "voicevox"
    name: str  # the Piper voice's file stem, or the VOICEVOX style id
    pace: float  # 1.15 = 15 % slower than the voice's own speed
    credit: str = ""  # shown on a closing card; "" when the voice asks for none


VOICES = {
    "en": Voice("en", "piper", "en_US-norman-medium", 1.15),
    # Style 10001 is VOICEVOX Nemo's 男声1.
    "ja": Voice("ja", "voicevox", "10001", 1.0, credit="音声：VOICEVOX Nemo"),
}


# ── what the voice is given to say ────────────────────────────────────────────

# English: what the voice should say for a written word. Applied in order;
# whatever is still camelCase afterwards is split into its words.
SAY_EN: dict[str, str] = {
    r"\bFoDE\b": "Foadee",
    r"\bOpenFOAM\b": "Open Foam",
    r"\bicoFoam\b": "eye-co foam",
    r"\bkEpsilon\b": "k epsilon",
    r"\bdeltaT\b": "delta T",
    r"\bfv(?=[A-Z])": "F V ",
    r"\bpitzDaily\b": "pits daily",
    r"\bParaView\b": "Para view",
    r"\bAllrun\.pre\b": "All run dot pre",
    r"\bAllrun\b": "All run",
    r"\bAllclean\b": "All clean",
    r"\b0\.orig/?": "zero dot orij",
    r"\b0/": "zero",
    r"\.m4\b": " dot M 4",
    r"\.md\b": " dot M D",
    r"(?<=[a-z])/(?=[a-zA-Z])": " slash ",
    r"\bREC\b": "rec",
    r"\bLES\b": "L E S",
    r"\bRAS\b": "R A S",
    r"\bguide-openfoam\b": "guide open foam",
    r"(?<=[a-z])Dict\b": " dict",
    r"(?<=[a-z])Par\b": " par",
}
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")

# Japanese: every English word is replaced by the katakana READINGS_JA gives it,
# because the engine spells out what it does not know ("LES" came out as "re").
# The spaces beside a replaced word go too -- the voice pauses at them -- and a
# number is joined to its counter. KANJI_JA is the kanji the engine misreads:
# 行 as a line of text is ぎょう, not くだり, and 空の ("empty") is からの, not
# そらの. 値 on its own is あたい, not ね; in a compound (物性値, 数値) the
# engine already reads it right. Add a rule when a movie is heard to say one wrong.
_JA_SPACES = re.compile(
    r"(?<=[0-9]) (?=[^\x00-\x7f])"
    r"|(?<=[^\x00-\x7f]) (?=[0-9A-Za-z#])"
    r"|(?<=[0-9A-Za-z)]) (?=[^\x00-\x7f])"
)
KANJI_JA: dict[str, str] = {
    r"(?<![実進移走代発通紀銀旅飛並直執遂先平])行(?=[をがでにはも、。目のとへま数])": "ぎょう",
    r"空(?=の)": "から",
    r"(?<![\u4e00-\u9fff])値": "あたい",
}
LATIN_WORD = re.compile(r"[A-Za-z#][A-Za-z0-9./#-]*")


def load_readings(path: Path = READINGS_JA) -> dict[str, str]:
    """The word -> katakana table. A malformed line is an error, not a skip."""
    readings: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("# "):
            continue
        word, _, reading = line.partition("\t")
        if not word.strip() or not reading.strip():
            raise ValueError(f"{path}:{number}: expected word<TAB>reading")
        readings[word.strip()] = reading.strip()
    return readings


def spoken_text(text: str, lang: str, readings: dict[str, str] | None = None) -> str:
    """*text* as the voice should be given it."""
    if lang != "ja":
        for pattern, say in SAY_EN.items():
            text = re.sub(pattern, say, text)
        return _CAMEL.sub(" ", text)
    table = load_readings() if readings is None else readings
    if table:
        longest_first = sorted(map(re.escape, table), key=len, reverse=True)
        words = re.compile(r" ?(?<![A-Za-z#])(" + "|".join(longest_first) + r")(?![A-Za-z]) ?")
        text = words.sub(lambda m: table[m.group(1)], text)
    text = _JA_SPACES.sub("", text)
    for pattern, reading in KANJI_JA.items():
        text = re.sub(pattern, reading, text)
    return text


# ── captions ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


def parse_srt(text: str) -> list[Cue]:
    def seconds(stamp: str) -> float:
        hours, minutes, rest = stamp.strip().replace(",", ".").split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(rest)

    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue
        start, end = (seconds(stamp) for stamp in lines[1].split("-->"))
        cues.append(Cue(start, end, " ".join(lines[2:])))
    return cues


def srt_text(cues: list[Cue]) -> str:
    def stamp(seconds: float) -> str:
        ms = round(seconds * 1000)
        return (f"{ms // 3_600_000:02d}:{ms // 60_000 % 60:02d}:"
                f"{ms // 1000 % 60:02d},{ms % 1000:03d}")

    return "\n".join(
        f"{n}\n{stamp(cue.start)} --> {stamp(cue.end)}\n{cue.text}\n"
        for n, cue in enumerate(cues, 1)
    )


# ── fitting the picture to the speech ─────────────────────────────────────────


@dataclass(frozen=True)
class Segment:
    """A stretch of the source picture and where its caption's speech starts."""

    start: float  # in the source movie
    end: float
    factor: float  # 1.0 = as recorded, 2.0 = twice as long
    speech_at: float  # in the narrated movie


@dataclass(frozen=True)
class Plan:
    lead: float  # source picture before the first caption, kept as it is
    segments: list[Segment]
    cues: list[Cue]  # the captions, timed to the narrated movie
    length: float  # of the narrated movie, without a credit card


def plan(cues: list[Cue], movie_length: float, speech: list[float],
         pad: float = PAD_SECONDS) -> Plan:
    """Where each caption's picture goes once it lasts as long as its speech.

    A caption's picture runs from its own start to the next caption's start
    (the last one's to the end of the movie), which is how the driver times
    them: a caption stands until the next is said.
    """
    if len(cues) != len(speech):
        raise ValueError(f"{len(cues)} captions but {len(speech)} recordings")
    bounds = [cue.start for cue in cues] + [movie_length]
    lead = bounds[0] if cues else movie_length
    clock = lead
    segments, timed = [], []
    for i, cue in enumerate(cues):
        start, end = bounds[i], bounds[i + 1]
        if end <= start:
            raise ValueError(f"caption {i + 1} has no time on screen")
        factor = max(1.0, (speech[i] + pad) / (end - start))
        segments.append(Segment(start, end, factor, clock))
        shown = (end - start) * factor
        timed.append(Cue(clock, clock + shown, cue.text))
        clock += shown
    return Plan(lead, segments, timed, clock)


def filter_graph(plan_: Plan, size: str, credit: str) -> str:
    """The ffmpeg filter graph: input 0 is the movie, 1.. each caption's speech."""
    if any(c in credit for c in "':%\\"):
        raise ValueError(f"credit text cannot hold ' : % or \\: {credit!r}")
    parts, video, audio = [], [], []
    if plan_.lead > 0.01:
        parts.append(f"[0:v]trim=0:{plan_.lead:.3f},setpts=PTS-STARTPTS[lead]")
        video.append("[lead]")
    for n, segment in enumerate(plan_.segments, 1):
        parts.append(f"[0:v]trim={segment.start:.3f}:{segment.end:.3f},"
                     f"setpts=(PTS-STARTPTS)*{segment.factor:.5f}[v{n}]")
        video.append(f"[v{n}]")
        parts.append(f"[{n}:a]aresample=48000,"
                     f"adelay={round(segment.speech_at * 1000)}:all=1[a{n}]")
        audio.append(f"[a{n}]")
    length = plan_.length
    if credit:
        parts.append(
            f"color=c=0x202428:s={size}:r={FPS}:d={CREDIT_SECONDS},"
            f"drawtext=fontfile={CREDIT_FONT}:text='{credit}':fontcolor=white:"
            "fontsize=h/20:x=(w-text_w)/2:y=(h-text_h)/2,format=yuv420p,setsar=1[credit]")
        video.append("[credit]")
        length += CREDIT_SECONDS
    parts.append(f"{''.join(video)}concat=n={len(video)}:v=1:a=0,fps={FPS}[v]")
    parts.append(f"{''.join(audio)}amix=inputs={len(audio)}:normalize=0,"
                 f"loudnorm=I=-16:TP=-1.5,apad=whole_dur={length:.3f}[a]")
    return ";".join(parts)


# ── speech ────────────────────────────────────────────────────────────────────


class EngineError(RuntimeError):
    pass


def _say_piper(voice: Voice, text: str, out: Path) -> None:
    model = os.environ.get("NARRATE_PIPER_VOICE", "")
    if not model or not Path(model).is_file():
        raise EngineError("NARRATE_PIPER_VOICE must name the Piper voice file "
                          f"({voice.name}.onnx)")
    if Path(model).name != f"{voice.name}.onnx":
        raise EngineError(f"NARRATE_PIPER_VOICE is {Path(model).name}, "
                          f"expected {voice.name}.onnx")
    command = [*shlex.split(os.environ.get("NARRATE_PIPER", "piper")),
               "-m", model, "-f", str(out), "--length-scale", str(voice.pace)]
    try:
        subprocess.run(command, input=text, text=True, check=True, capture_output=True)
    except FileNotFoundError as exc:
        raise EngineError(f"Piper not found ({command[0]}); set NARRATE_PIPER") from exc
    except subprocess.CalledProcessError as exc:
        raise EngineError(f"Piper failed: {exc.stderr.strip()[-300:]}") from exc


def _say_voicevox(voice: Voice, text: str, out: Path) -> None:
    url = os.environ.get("VOICEVOX_URL", "http://127.0.0.1:50121")

    def post(path: str, body: bytes = b"") -> bytes:
        request = urllib.request.Request(
            url + path, data=body, method="POST",
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=300) as reply:
            return bytes(reply.read())

    try:
        query = json.loads(post(
            f"/audio_query?speaker={voice.name}&text={urllib.parse.quote(text)}"))
        query["speedScale"] = 1.0 / voice.pace
        out.write_bytes(post(f"/synthesis?speaker={voice.name}", json.dumps(query).encode()))
    except (urllib.error.URLError, OSError) as exc:
        raise EngineError(f"no VOICEVOX engine at {url} ({exc}); start it, "
                          "or set VOICEVOX_URL") from exc


ENGINES: dict[str, Callable[[Voice, str, Path], None]] = {
    "piper": _say_piper,
    "voicevox": _say_voicevox,
}


def cache_name(voice: Voice, spoken: str) -> str:
    key = "\x1f".join((voice.engine, voice.name, f"{voice.pace:.3f}", spoken))
    return hashlib.sha1(key.encode("utf-8")).hexdigest() + ".wav"


def say(voice: Voice, text: str, cache: Path,
        readings: dict[str, str] | None = None) -> Path:
    """The recording of *text*, made now unless the cache already holds it."""
    spoken = spoken_text(text, voice.lang, readings)
    target = cache / cache_name(voice, spoken)
    if not target.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        fresh = target.with_suffix(".part")
        ENGINES[voice.engine](voice, spoken, fresh)
        fresh.replace(target)
    return target


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as wav:
        return wav.getnframes() / wav.getframerate()


# ── one movie ─────────────────────────────────────────────────────────────────


def _probe(args: list[str], path: Path) -> str:
    result = subprocess.run(["ffprobe", "-v", "error", *args, str(path)],
                            check=True, capture_output=True, text=True)
    return result.stdout.strip()


def caption_file(scene: str, lang: str) -> Path:
    return DEMO_DIR / (f"{scene}.srt" if lang == "en" else f"{scene}.{lang}.srt")


def narrate(scene: str, voice: Voice, out_dir: Path) -> Path:
    """Write the narrated movie and its caption file; returns the movie."""
    movie = DEMO_DIR / f"{scene}.mp4"
    captions = caption_file(scene, voice.lang)
    for needed in (movie, captions):
        if not needed.is_file():
            raise FileNotFoundError(needed)
    if voice.credit and not CREDIT_FONT.is_file():
        raise FileNotFoundError(f"{CREDIT_FONT} (the credit card's font)")
    cues = parse_srt(captions.read_text(encoding="utf-8"))
    recordings = [say(voice, cue.text, out_dir / "cache") for cue in cues]
    length = float(_probe(["-show_entries", "format=duration", "-of", "csv=p=0"], movie))
    size = _probe(["-select_streams", "v:0", "-show_entries", "stream=width,height",
                   "-of", "csv=p=0:s=x"], movie)
    laid_out = plan(cues, length, [wav_seconds(path) for path in recordings])

    stem = scene if voice.lang == "en" else f"{scene}.{voice.lang}"
    target = out_dir / f"{stem}.mp4"
    command = ["ffmpeg", "-y", "-v", "error", "-i", str(movie)]
    for path in recordings:
        command += ["-i", str(path)]
    command += ["-filter_complex", filter_graph(laid_out, size, voice.credit),
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
                "-movflags", "+faststart", str(target)]
    subprocess.run(command, check=True)
    target.with_suffix(".srt").write_text(srt_text(laid_out.cues), encoding="utf-8")

    slowest = max((segment.factor for segment in laid_out.segments), default=1.0)
    note = "" if slowest < 1.005 else f", slowest scene {slowest:.2f}x"
    print(f"  {target.relative_to(out_dir.parent) if out_dir.parent in target.parents else target}"
          f"  {length:.0f}s -> {laid_out.length:.0f}s{note}")
    return target


def needed_seconds(scene: str, voices: list[Voice], cache: Path) -> dict[str, float]:
    """For each English caption, how long it must stay up to be said in full.

    The longest of the languages, since one take serves them all -- the
    Japanese captions reuse the English timings.
    """
    english = parse_srt(caption_file(scene, "en").read_text(encoding="utf-8"))
    need = [0.0] * len(english)
    for voice in voices:
        cues = parse_srt(caption_file(scene, voice.lang).read_text(encoding="utf-8"))
        if len(cues) != len(english):
            raise ValueError(f"{scene}: {len(cues)} {voice.lang} captions, "
                             f"{len(english)} English")
        for i, cue in enumerate(cues):
            need[i] = max(need[i], wav_seconds(say(voice, cue.text, cache)) + PAD_SECONDS)
    return {cue.text: round(seconds, 3) for cue, seconds in zip(english, need)}


def scenes_on_disk() -> list[str]:
    return sorted(path.stem for path in DEMO_DIR.glob("*.srt")
                  if not path.name.endswith(".ja.srt"))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("scenes", nargs="*", metavar="SCENE", help="movie(s) to narrate")
    parser.add_argument("--all", action="store_true", help="every movie with a caption file")
    parser.add_argument("--lang", nargs="+", choices=sorted(VOICES), default=sorted(VOICES),
                        help="language(s) (default: all)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, metavar="DIR",
                        help=f"output folder (default: {DEFAULT_OUT.relative_to(ROOT)})")
    parser.add_argument("--durations", type=Path, metavar="FILE",
                        help="write how long each caption takes to say, for "
                             "demo_driver.py --narration, and make no movie")
    args = parser.parse_args()

    scenes = scenes_on_disk() if args.all else args.scenes
    if not scenes:
        parser.error("name a scene, or pass --all")
    unknown = [scene for scene in scenes if not caption_file(scene, "en").is_file()]
    if unknown:
        sys.exit(f"Error: no caption file for {', '.join(unknown)}")
    if not shutil.which("ffmpeg"):
        sys.exit("Error: ffmpeg is not installed")
    voices = [VOICES[lang] for lang in args.lang]

    try:
        if args.durations:
            need: dict[str, float] = {}
            for scene in scenes:
                need.update(needed_seconds(scene, voices, args.out / "cache"))
            args.durations.write_text(
                json.dumps(need, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{len(need)} captions -> {args.durations}")
            return
        args.out.mkdir(parents=True, exist_ok=True)
        for scene in scenes:
            print(scene)
            for voice in voices:
                narrate(scene, voice, args.out)
    except (EngineError, FileNotFoundError, ValueError) as exc:
        sys.exit(f"Error: {exc}")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Error: {exc.cmd[0]} failed")


if __name__ == "__main__":
    main()
