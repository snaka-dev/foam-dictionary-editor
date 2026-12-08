# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""tools/narrate.py and the driver's --narration pacing, without an engine.

Speech needs Piper or a running VOICEVOX and a movie needs a recorded take, so
neither is made here. What is checked is everything around them that decides
whether a narrated movie is right: the text the voice is given, where each
caption's speech lands, and how long a paced take holds a caption.

The reading table has the test that matters most. The Japanese voice spells out
an English word it does not know, and nothing fails when it does -- the movie
simply says nonsense at that point. So a transcript holding a word the table
does not list is a failure here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import narrate  # noqa: E402
from demo_driver import Captions, load_spec, read_narration  # noqa: E402

DEMO_DIR = ROOT / "docs" / "demo"
SPEC_PATH = ROOT / "tools" / "demo_specs.json"


class TestSpokenText:
    def test_english_names_are_said_as_words(self):
        said = narrate.spoken_text("FoDE opens controlDict and fvSchemes in 0.orig.", "en")
        assert said == "Foadee opens control dict and F V Schemes in zero dot orij."

    def test_english_camel_case_is_split(self):
        assert narrate.spoken_text("snappyHexMesh, then mergeMeshes", "en") == (
            "snappy Hex Mesh, then merge Meshes"
        )

    def test_japanese_word_is_replaced_with_its_spaces(self):
        table = {"FoDE": "フォーディー", "Allrun": "オールラン"}
        said = narrate.spoken_text("そこで FoDE は Allrun を読みます。", "ja", table)
        assert said == "そこでフォーディーはオールランを読みます。"

    def test_japanese_longest_word_wins(self):
        table = {"blockMesh": "ブロックメッシュ", "blockMeshDict": "ブロックメッシュディクト"}
        assert narrate.spoken_text("blockMeshDict を開く", "ja", table) == (
            "ブロックメッシュディクトを開く"
        )

    def test_japanese_number_joins_its_counter(self):
        assert narrate.spoken_text("2 つのケース", "ja", {}) == "2つのケース"

    @pytest.mark.parametrize("text, said", [
        ("その行を読む", "そのぎょうを読む"),
        ("スクリプトの 1 行です", "スクリプトの1ぎょうです"),
        ("実行を受け持ちます", "実行を受け持ちます"),
        ("並行で進めます", "並行で進めます"),
        ("空のエディタから", "からのエディタから"),
        ("空のままです", "からのままです"),
        ("どんな値を取るのか", "どんなあたいを取るのか"),
        ("値のコピー", "あたいのコピー"),
        ("それぞれの物性値があり", "それぞれの物性値があり"),
    ])
    def test_japanese_misread_kanji_are_spelled_out(self, text, said):
        assert narrate.spoken_text(text, "ja", {}) == said


class TestReadings:
    def test_every_english_word_in_the_transcripts_has_a_reading(self):
        table = narrate.load_readings()
        left: dict[str, set[str]] = {}
        for path in sorted(DEMO_DIR.glob("*.ja.srt")):
            for cue in narrate.parse_srt(path.read_text(encoding="utf-8")):
                for word in narrate.LATIN_WORD.findall(
                    narrate.spoken_text(cue.text, "ja", table)
                ):
                    left.setdefault(word, set()).add(path.name)
        assert not left, (
            "add a reading to tools/narration_readings_ja.tsv for: "
            + ", ".join(f"{word} ({', '.join(sorted(files))})" for word, files in left.items())
        )

    def test_readings_are_katakana(self):
        for word, reading in narrate.load_readings().items():
            assert all("ァ" <= c <= "ヶ" or c == "ー" for c in reading), (word, reading)

    def test_malformed_line_is_an_error(self, tmp_path):
        table = tmp_path / "readings.tsv"
        table.write_text("# a note\nFoDE\tフォーディー\nAllrun\n", encoding="utf-8")
        with pytest.raises(ValueError, match=r"readings\.tsv:3"):
            narrate.load_readings(table)

    def test_word_starting_with_hash_is_a_word_not_a_note(self, tmp_path):
        table = tmp_path / "readings.tsv"
        table.write_text("# a note\n#includeFunc\tインクルードファンク\n", encoding="utf-8")
        assert narrate.load_readings(table) == {"#includeFunc": "インクルードファンク"}


class TestCaptions:
    def test_srt_round_trip(self):
        cues = [narrate.Cue(0.0, 10.256, "one"), narrate.Cue(10.256, 3725.5, "two")]
        text = narrate.srt_text(cues)
        assert "00:00:10,256 --> 01:02:05,500" in text
        assert narrate.parse_srt(text) == cues

    def test_every_tracked_caption_file_parses(self):
        for path in sorted(DEMO_DIR.glob("*.srt")):
            cues = narrate.parse_srt(path.read_text(encoding="utf-8"))
            assert cues and all(cue.text for cue in cues), path.name


class TestPlan:
    CUES = [narrate.Cue(2.0, 10.0, "a"), narrate.Cue(10.0, 14.0, "b")]

    def test_speech_that_fits_leaves_the_picture_alone(self):
        laid_out = narrate.plan(self.CUES, 20.0, [5.0, 3.0], pad=0.5)
        assert [segment.factor for segment in laid_out.segments] == [1.0, 1.0]
        assert laid_out.length == 20.0
        assert laid_out.cues == [narrate.Cue(2.0, 10.0, "a"), narrate.Cue(10.0, 20.0, "b")]

    def test_long_speech_stretches_its_own_scene_only(self):
        laid_out = narrate.plan(self.CUES, 20.0, [11.5, 3.0], pad=0.5)
        first, second = laid_out.segments
        assert first.factor == pytest.approx(1.5)
        assert second.factor == 1.0
        # The second caption is spoken when its picture starts, 4 s later.
        assert second.speech_at == pytest.approx(14.0)
        assert laid_out.length == pytest.approx(24.0)

    def test_last_caption_runs_to_the_end_of_the_movie(self):
        laid_out = narrate.plan(self.CUES, 20.0, [1.0, 14.5], pad=0.5)
        assert laid_out.segments[1].factor == pytest.approx(1.5)

    def test_recordings_must_match_captions(self):
        with pytest.raises(ValueError, match="2 captions but 1"):
            narrate.plan(self.CUES, 20.0, [1.0])

    def test_filter_graph_places_each_recording(self):
        graph = narrate.filter_graph(narrate.plan(self.CUES, 20.0, [11.5, 3.0], pad=0.5),
                                     "1280x800", "")
        assert "[0:v]trim=0:2.000" in graph
        assert "setpts=(PTS-STARTPTS)*1.50000[v1]" in graph
        assert "[2:a]aresample=48000,adelay=14000:all=1[a2]" in graph
        assert "concat=n=3" in graph and "drawtext" not in graph
        assert "apad=whole_dur=24.000" in graph

    def test_credit_card_lengthens_the_movie(self):
        graph = narrate.filter_graph(narrate.plan(self.CUES, 20.0, [1.0, 1.0]),
                                     "1280x800", narrate.VOICES["ja"].credit)
        assert "text='音声：VOICEVOX Nemo'" in graph
        assert "concat=n=4" in graph
        assert f"apad=whole_dur={20.0 + narrate.CREDIT_SECONDS:.3f}" in graph

    def test_credit_that_would_break_the_filter_is_refused(self):
        with pytest.raises(ValueError):
            narrate.filter_graph(narrate.plan(self.CUES, 20.0, [1.0, 1.0]), "1280x800", "a:b")


class TestVoices:
    def test_japanese_voice_carries_its_credit(self):
        # VOICEVOX Nemo's terms: the audio may be used only with this credit.
        assert "VOICEVOX Nemo" in narrate.VOICES["ja"].credit

    def test_cache_is_keyed_by_everything_that_changes_the_sound(self):
        voice = narrate.VOICES["en"]
        slower = narrate.Voice(voice.lang, voice.engine, voice.name, voice.pace + 0.1)
        names = {narrate.cache_name(voice, "hello"), narrate.cache_name(voice, "hello."),
                 narrate.cache_name(slower, "hello"),
                 narrate.cache_name(narrate.VOICES["ja"], "hello")}
        assert len(names) == 4

    def test_cached_speech_needs_no_engine(self, tmp_path, monkeypatch):
        voice = narrate.VOICES["en"]
        cached = tmp_path / narrate.cache_name(voice, narrate.spoken_text("FoDE", "en"))
        cached.write_bytes(b"RIFF")
        monkeypatch.setitem(narrate.ENGINES, "piper",
                            lambda *_: pytest.fail("engine called for cached speech"))
        assert narrate.say(voice, "FoDE", tmp_path) == cached

    def test_failed_speech_leaves_nothing_in_the_cache(self, tmp_path, monkeypatch):
        def fail(_voice, _text, out):
            out.write_bytes(b"half")
            raise narrate.EngineError("stopped")

        monkeypatch.setitem(narrate.ENGINES, "piper", fail)
        with pytest.raises(narrate.EngineError):
            narrate.say(narrate.VOICES["en"], "hello", tmp_path)
        assert not list(tmp_path.glob("*.wav"))


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class TestPacedTake:
    """demo_driver.py --narration: a caption stays up until it has been said."""

    def test_caption_is_held_for_what_is_left_of_its_speech(self):
        clock = _Clock()
        captions = Captions({"first": 10.0, "second": 2.0}, clock)
        assert captions.hold_ms() == 0  # nothing said yet
        captions.mark("", "first")
        clock.now += 4.0
        assert captions.hold_ms() == 6000
        clock.now += 7.0
        assert captions.hold_ms() == 0  # its steps already took longer
        captions.mark("", "second")
        assert captions.hold_ms() == 2000

    def test_beat_without_words_does_not_end_the_hold(self):
        clock = _Clock()
        captions = Captions({"first": 10.0}, clock)
        captions.mark("", "first")
        clock.now += 3.0
        captions.mark("a beat", "")
        assert captions.hold_ms() == 7000

    def test_unpaced_take_holds_nothing(self):
        captions = Captions(clock=_Clock())
        captions.mark("", "first")
        assert captions.hold_ms() == 0

    def test_last_caption_stays_for_its_speech(self, tmp_path):
        clock = _Clock()
        captions = Captions({"only": 9.5}, clock)
        captions.mark("", "only")
        captions.write_srt(tmp_path / "take.srt")
        (cue,) = narrate.parse_srt((tmp_path / "take.srt").read_text(encoding="utf-8"))
        assert cue.end - cue.start == pytest.approx(9.5)

    def _scene(self, tmp_path):
        return load_spec(SPEC_PATH, tmp_path, tmp_path)[0]

    def test_narration_file_is_cut_to_the_scene(self, tmp_path):
        scene = self._scene(tmp_path)
        said = [step["say"] for step in scene.steps if step.get("say")]
        path = tmp_path / "need.json"
        path.write_text(json.dumps({**{text: 5 for text in said}, "another scene": 9}),
                        encoding="utf-8")
        assert read_narration(path, scene) == {text: 5.0 for text in said}

    def test_narration_file_missing_a_caption_is_refused(self, tmp_path):
        scene = self._scene(tmp_path)
        path = tmp_path / "need.json"
        path.write_text(json.dumps({"something else": 5}), encoding="utf-8")
        with pytest.raises(ValueError, match="no time for"):
            read_narration(path, scene)

    def test_narration_file_must_be_text_to_seconds(self, tmp_path):
        path = tmp_path / "need.json"
        path.write_text(json.dumps({"a": "long"}), encoding="utf-8")
        with pytest.raises(ValueError, match="caption text to seconds"):
            read_narration(path, self._scene(tmp_path))
