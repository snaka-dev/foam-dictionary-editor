"""PathMasker, Markdown rendering and generate_guide."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from services.lesson import (
    GuideRefused,
    LessonRecorder,
    LessonWriteRefused,
    PathMasker,
    build_steps,
    default_variable,
    generate_guide,
    render_markdown,
)
from tests.services._lesson_helpers import ALPHA, CONTROL, Clock, Wording, make_case, write


class TestPathMasker:
    def m(self):
        return PathMasker("CASES", "/home/a/lessons", "/home/a")

    def test_root_then_home(self):
        m = self.m()
        assert m.mask("cd /home/a/lessons/damBreak") == "cd $CASES/damBreak"
        assert m.mask("/home/a/other") == "~/other"

    def test_partial_component_is_not_replaced(self):
        m = self.m()
        assert m.mask("/home/a/lessons2/x") == "~/lessons2/x"
        assert m.mask("/home/a/lessons-b") == "~/lessons-b"
        assert m.mask("/home/ab/x") == "/home/ab/x"

    def test_trailing_slash_and_end_of_text(self):
        m = PathMasker("CASES", "/home/a/lessons/", "/home/a/")
        assert m.mask("/home/a/lessons/") == "$CASES/"
        assert m.mask("in /home/a/lessons.") == "in $CASES."
        assert m.mask("/home/a/lessons") == "$CASES"

    def test_realpath_is_masked_too(self, tmp_path):
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "link"
        link.symlink_to(real)
        m = PathMasker("X", str(link), "/nonexistent-home")
        assert m.mask(f"{real}/c and {link}/c") == "$X/c and $X/c"

    def test_quoted_and_in_code(self):
        m = self.m()
        assert m.mask('cd "/home/a/lessons/x" && ls') == 'cd "$CASES/x" && ls'
        assert m.mask("x=/home/a/lessons/y") == "x=$CASES/y"

    def test_leaks(self):
        m = self.m()
        assert m.leaks("see /home/a/lessons/x")
        assert m.leaks("/home/a/z")
        assert not m.leaks("/home/ab/z")

    def test_default_variable(self, tmp_path):
        run = tmp_path / "run"
        case = run / "c"
        case.mkdir(parents=True)
        assert default_variable(str(case), {"FOAM_RUN": str(run)}) == ("FOAM_RUN", str(run))
        assert default_variable(str(case), {}) == ("CASES", str(run))
        assert default_variable(str(case), {"FOAM_RUN": str(tmp_path / "other")})[0] == "CASES"


def _session(tmp_path: Path) -> Path:
    case = make_case(tmp_path / "lessons")
    clock = Clock()
    rec = LessonRecorder.start(str(case), "CASES", str(tmp_path / "lessons"), resume=False, now=clock)
    clock.tick()
    path = case / "system" / "controlDict"
    sid = rec.record_save(str(path), CONTROL, CONTROL.replace("endTime 0.5", "endTime 1"))
    write(path, CONTROL.replace("endTime 0.5", "endTime 1"), mtime=1010.0)
    shot = rec.new_shot_path(sid or "", "tree")
    Path(shot).write_bytes(b"PNG")
    rec.attach_shot(sid or "", "tree", shot)
    clock.tick()
    rec.record_command(f"cd {case} && setFields 2>&1 | tee log.setFields")
    write(case / "0" / "alpha.water", ALPHA.replace("uniform 0", "uniform 1"), mtime=1021.0)
    write(case / "log.setFields", "End\n", mtime=1022.0)
    clock.tick()
    rec.record_note("Check the water")
    rec.stop()
    return case


class TestRender:
    def test_small_session(self, tmp_path):
        case = _session(tmp_path)
        steps = build_steps(str(case), step_state=lambda d, log: "done")
        masker = PathMasker("CASES", str(tmp_path / "lessons"), str(tmp_path))
        res = render_markdown(steps, Wording(), masker, case_name="damBreak")
        assert res.markdown == (
            "# Guide to damBreak\n\n"
            "$CASES is where your cases live.\n\n"
            "## Step 1 (file_edit)\n\n"
            "Edit system/controlDict.\n\n"
            "Set `endTime` from 0.5 to 1.\n\n"
            "> Time at which the run stops, when stopAt is 'endTime'.\n\n"
            "![step 1 tree](images/step-01-tree.png)\n\n"
            "## Step 2 (command)\n\n"
            "Run:\n\n"
            "```bash\ncd $CASES/damBreak && setFields 2>&1 | tee log.setFields\n```\n\n"
            "Result: done.\n\n"
            "Wrote 0/alpha.water.\n\n"
            "## Step 3 (note)\n\n"
            "Check the water\n"
        )
        assert res.images[0][1] == "images/step-01-tree.png"
        assert res.leaks == []

    def test_leak_needs_a_shot(self, tmp_path):
        case = _session(tmp_path)
        steps = build_steps(str(case), step_state=lambda d, log: "done")
        masker = PathMasker("CASES", str(tmp_path / "lessons"), str(tmp_path))

        class Leaky(Wording):
            def file_edit_intro(self, file: str) -> str:
                return f"Edit {tmp_path}/lessons/{file}."

        res = render_markdown(steps, Leaky(), masker, case_name="c")
        assert res.leaks == [1]
        assert str(tmp_path) not in res.markdown

    def test_created_or_deleted_file_is_not_opened_first(self):
        """'Edit X.' does not go before 'Create X:' or 'Delete X.'."""
        from services.lesson import FileCreated, FileDeleted, FileEditStep, ValueChange
        masker = PathMasker("CASES", "/nowhere", "/nohome")
        steps = [
            FileEditStep(event_id="e1", time=1.0, rel_path="system/new",
                         changes=(FileCreated(text="a 1;"),)),
            FileEditStep(event_id="e2", time=2.0, rel_path="system/old", changes=(FileDeleted(),)),
            FileEditStep(event_id="e3", time=3.0, rel_path="system/controlDict",
                         changes=(ValueChange(key_path="endTime", old="1", new="2", node_type="scalar"),)),
        ]
        md = render_markdown(steps, Wording(), masker, case_name="c").markdown
        assert "Create system/new:" in md and "Edit system/new." not in md
        assert "Delete system/old." in md and "Edit system/old." not in md
        assert "Edit system/controlDict." in md

    def test_fence_grows_around_backticks(self):
        from services.lesson._render import _fence
        assert _fence("a ``` b").startswith("````")

    def test_outside_edit_warning(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = LessonRecorder.start(str(case), "C", str(tmp_path), resume=False, now=clock)
        clock.tick()
        rec.record_note("first")
        write(case / "system" / "controlDict", CONTROL.replace("0.5", "7"), mtime=1500.0)
        clock.tick()
        rec.record_note("second")
        steps = build_steps(str(case))
        res = render_markdown(steps, Wording(), PathMasker("C", str(tmp_path), "/h"), case_name="c")
        assert "WARNING system/controlDict changed between step 1 and 2." in res.markdown


class TestGenerateGuide:
    def test_writes_guide_and_images(self, tmp_path):
        case = _session(tmp_path)
        out = tmp_path / "guide_out"
        report = generate_guide(str(case), str(out), Wording(), home=str(tmp_path), env={})
        assert report.steps == 3 and report.leak_steps == ()
        assert (out / "guide.md").read_text().startswith("# Guide to damBreak")
        assert (out / "images" / "step-01-tree.png").read_bytes() == b"PNG"
        assert report.files[0] == str(out / "guide.md") and len(report.files) == 2

    @pytest.mark.parametrize("sub, code", [
        ("system/guide", "case_dir"),
        ("constant", "case_dir"),
        ("0", "case_dir"),
        (".fode-lesson/out", "lesson_dir"),
    ])
    def test_refuses_inside_case_dirs(self, tmp_path, sub, code):
        case = _session(tmp_path)
        with pytest.raises(GuideRefused) as err:
            generate_guide(str(case), str(case / sub), Wording(), home="/h", env={})
        assert err.value.code == code
        assert not (case / sub / "guide.md").exists()

    def test_allowed_beside_the_case(self, tmp_path):
        case = _session(tmp_path)
        generate_guide(str(case), str(case / "guide"), Wording(), home="/h", env={})
        assert (case / "guide" / "guide.md").exists()

    def test_no_recording(self, tmp_path):
        case = make_case(tmp_path)
        with pytest.raises(ValueError):
            generate_guide(str(case), str(tmp_path / "o"), Wording(), home="/h", env={})

    def test_leaks_can_block_writing(self, tmp_path):
        case = _session(tmp_path)

        class Leaky(Wording):
            def file_edit_intro(self, file: str) -> str:
                return f"Edit {tmp_path}/lessons/{file}."

        report = generate_guide(
            str(case), str(tmp_path / "o2"), Leaky(), home="/h", env={}, allow_leaks=False
        )
        assert report.leak_steps == (1,) and report.files == ()
        assert not os.path.exists(tmp_path / "o2")


class TestGuidePicturesStayInTheRecording:
    """events.jsonl is a file in the case: what it says about a picture is
    not trusted to name a file outside the recording or the image folder."""

    @staticmethod
    def _rewrite_shot(case: Path, old: str, new: str) -> None:
        events = case / ".fode-lesson" / "events.jsonl"
        text = events.read_text()
        assert old in text
        events.write_text(text.replace(old, new))

    def _shot_name(self, case: Path) -> str:
        return os.listdir(case / ".fode-lesson" / "shots")[0]

    def test_a_file_outside_the_recording_is_not_copied(self, tmp_path):
        case = _session(tmp_path)
        (tmp_path / "secret.png").write_bytes(b"SECRET")
        self._rewrite_shot(case, self._shot_name(case), "../../../../secret.png")
        out = tmp_path / "out"
        report = generate_guide(str(case), str(out), Wording(), home=str(tmp_path), env={})
        assert report.missing_images == 1
        assert os.listdir(out / "images") == []
        assert "step-01-tree" not in (out / "guide.md").read_text()

    def test_a_link_in_shots_is_not_followed(self, tmp_path):
        case = _session(tmp_path)
        (tmp_path / "secret.png").write_bytes(b"SECRET")
        shot = case / ".fode-lesson" / "shots" / self._shot_name(case)
        shot.unlink()
        shot.symlink_to(tmp_path / "secret.png")
        out = tmp_path / "out"
        generate_guide(str(case), str(out), Wording(), home=str(tmp_path), env={})
        assert os.listdir(out / "images") == []

    def test_a_kind_cannot_name_a_place_outside_the_image_folder(self, tmp_path):
        case = _session(tmp_path)
        self._rewrite_shot(case, '"kind":"tree"', '"kind":"/../../escaped"')
        out = tmp_path / "out"
        generate_guide(str(case), str(out), Wording(), home=str(tmp_path), env={})
        assert not (tmp_path / "escaped.png").exists()
        assert not (out / "escaped.png").exists()
        assert os.listdir(out / "images") == []


class TestCasePathsRefusal:
    def test_symlinked_lesson_dir_is_refused(self, tmp_path):
        case = make_case(tmp_path)
        rec = LessonRecorder.start(str(case), "C", str(tmp_path), resume=False, now=Clock())
        d = case / ".fode-lesson"
        events = d / "events.jsonl"
        events.unlink()
        outside = tmp_path / "elsewhere.jsonl"
        outside.write_text("")
        events.symlink_to(outside)
        with pytest.raises(LessonWriteRefused):
            rec.record_note("x")
        assert outside.read_text() == ""
