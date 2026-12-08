# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Shinji NAKAGAWA
"""Guards on `tools/fode-reader-paths.json`, FoDE's half of the version-tag oracle.

The file tells foamlore where each dictionary's keys are read, so it can measure
`supported_in` instead of FoDE hand-asserting it — see DEVELOPER.md and
docs/foamlore-schema-spec.md item 11.

Two failure modes are worth a test. The `keys` list is derived from the live
registry, so it goes stale the moment a schema entry's tag changes; and a
`readers` entry that names a path no OpenFOAM release has is a silent
"UNSEEN everywhere" for that whole dictionary, which reads as both forks
dropping it. The first is checked here unconditionally. The second needs a
source tree and is checked only when one is present.
"""
from __future__ import annotations

import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "tools" / "fode-reader-paths.json"

#: Trees to validate reader paths against, if any is on this machine. One per
#: fork is enough: a path is checked for existing *somewhere*, not everywhere.
CANDIDATE_TREES = (
    Path.home() / "FoDE" / "openfoam-sources" / "OpenFOAM-12",
    Path("/usr/lib/openfoam/openfoam2606"),
    # The zoneGenerators era: several v3 readers exist from Foundation 13 only.
    Path("/opt/openfoam13"),
    Path("/opt/openfoam14"),
)

#: foamlore's pinned checkouts, one per release, named as `first`/`last` and
#: `read_by` bounds name them. Used only when present.
FOAMLORE_SOURCES = ROOT.parent / "foamlore" / "sources"
RELEASES = {
    "foundation": [f"foundation-{v}" for v in range(7, 15)],
    "opencfd": ["opencfd-v" + v for v in (
        "2106 2112 2206 2212 2306 2312 2406 2412 2506 2512 2606").split()],
}


def _path_of(entry):
    """The path of a plain or bounded reader entry."""
    return entry["path"] if isinstance(entry, dict) else entry


def _span(fork, bounds):
    """The releases of *fork* inside *bounds* (a `first`/`last` mapping)."""
    rels = RELEASES[fork]
    lo = rels.index(bounds.get("first", rels[0]))
    hi = rels.index(bounds.get("last", rels[-1]))
    assert lo <= hi, f"{bounds} is an empty span"
    return rels[lo:hi + 1]


def _forks_of(readers_key):
    return list(RELEASES) if readers_key == "*" else [readers_key]


@pytest.fixture(scope="module")
def payload():
    assert MAP.is_file(), f"{MAP.name} is missing; run tools/gen_reader_paths.py"
    return json.loads(MAP.read_text(encoding="utf-8"))


def test_map_is_current(payload):
    """Regenerating must reproduce the committed file byte for byte.

    `keys` carries each entry's currently claimed tag so foamlore's first pass
    is a diff rather than a replacement. A stale file would diff against tags
    FoDE no longer holds, and the mismatch would look like a measurement
    disagreeing with the schema when it is only disagreeing with history.
    """
    result = subprocess.run(
        [sys.executable, "tools/gen_reader_paths.py", "--check"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_shape_matches_the_agreed_schema(payload):
    """The fields foamlore's HANDOFF.md specifies, and their invariants."""
    assert payload["schema"] == "fode-reader-paths/v3.1"
    tags = _known_tags()
    assert payload["dictionaries"], "no dictionaries in the map"

    for d in payload["dictionaries"]:
        where = d["file"]
        # A case-relative path, not a bare name: constant/physicalProperties
        # and a system/ file of a similar name are different dictionaries.
        assert "/" in where, f"{where} is not case-relative"
        assert where.split("/")[0] in ("system", "constant"), where

        readers = d["readers"]
        assert readers, f"{where} has an empty readers map — foamlore treats a "
        # A fork key replaces "*" rather than merging, so a map with neither a
        # "*" default nor an entry for a fork says nothing about that fork.
        # A fork `read_by` marks None reads the file in no release and needs
        # no readers.
        never = {f for f, c in d.get("read_by", {}).items() if c is None}
        assert "*" in readers or set(RELEASES) - never <= set(readers), (
            f"{where} has neither a '*' default nor every reading fork named")
        for fork, paths in readers.items():
            assert paths, f"{where}/{fork} has no reader paths"
            for entry in paths:
                # v2: a nested list is an alternative group -- one reader that
                # upstream renamed, so at least one member exists per release
                # rather than all of them. A group of one is meaningless and a
                # sign the author meant a plain path.
                group = entry if isinstance(entry, list) else [entry]
                if isinstance(entry, list):
                    assert len(group) > 1, f"{where}: {entry} is a group of one"
                # v3: a reader may be bounded, {"path", "first", "last"}, for
                # one that starts or stops while the file is still read. A
                # bound names a release of the fork it is declared under, and
                # a bounded entry with no bound is a plain path misspelt.
                # v3.1: or shared, a library whose literals alone are a
                # candidate for hand dismissal rather than evidence.
                if isinstance(entry, dict):
                    assert set(entry) <= {"path", "first", "last", "shared"}, entry
                    assert entry.get("shared", True) is True, entry
                    assert {"first", "last", "shared"} & set(entry), (
                        f"{where}: {entry} has no bound and is not shared; "
                        "write the bare path")
                    for f in _forks_of(fork):
                        _span(f, entry)
                    group = [entry["path"]]
                for p in group:
                    assert isinstance(p, str), f"{where}: {p!r} is not a path"
                    assert not p.startswith("/"), f"{where}: {p} is not tree-relative"
                    assert p.split("/")[0] in ("src", "applications"), p

        # v3: `read_by` says which releases read the file at all. A fork it
        # names is either None (no release) or bounded with a witness; any
        # other fork reads the file everywhere and must have readers.
        read_by = d.get("read_by", {})
        assert set(read_by) <= set(RELEASES), read_by
        for fork in RELEASES:
            claim = read_by.get(fork, {})
            if claim is None:
                continue
            assert readers.get(fork, readers.get("*")), (
                f"{where} is read by {fork} but names no readers for it")
            if fork in read_by:
                assert set(claim) <= {"first", "last", "witness"}, claim
                assert {"first", "last"} & set(claim), claim
                assert claim["witness"].split("/")[0] in ("src", "applications")
                _span(fork, claim)

        assert d["keys"], f"{where} contributes no keys"
        for k in d["keys"]:
            # v3: every claim, as the tag strings themselves; [] for a
            # status-only row. v2 sent BOTH alone and so sent nothing for the
            # dictionaries whose claims are all narrower spans.
            assert isinstance(k["claimed"], list), k
            assert set(k["claimed"]) <= tags, (
                f"{where}: {k} claims a tag schemas/_base.py does not define")
            assert "." not in k["key"], (
                f"{k['key']} still carries a parent prefix; the source contains "
                "the bare name")


def _known_tags():
    """Every version-tag string schemas/_base.py defines."""
    base = importlib.import_module("schemas._base")
    return {v for n, v in vars(base).items()
            if n.isupper() and isinstance(v, str)
            and v.startswith(("Foundation v", "OpenCFD v"))}


def test_every_new_dictionary_sends_its_narrow_claims(payload):
    """The v2 gap, closed: dictionaries tagged only with narrower spans.

    topoSetDict's claims are all `Foundation v7-v13`-style spans, so a
    BOTH-only map gave it no keys and foamlore had nothing to measure.
    """
    by_file = {d["file"]: d for d in payload["dictionaries"]}
    topo = {k["key"]: k["claimed"] for k in by_file["system/topoSetDict"]["keys"]}
    assert "Foundation v7-v14" in topo["actions"]
    sf = {k["key"]: k["claimed"] for k in by_file["system/setFieldsDict"]["keys"]}
    assert "Foundation v7-v13" in sf["regions"]
    fv = by_file["system/fvConstraints"]
    assert fv["read_by"]["opencfd"] is None
    assert fv["read_by"]["foundation"]["first"] == "foundation-9"
    # Status-only rows travel with an empty claim rather than being dropped.
    assert any(k["claimed"] == [] for k in fv["keys"])


def test_lninclude_is_excluded(payload):
    """OpenCFD's build symlinks would double-count every literal.

    `src/OpenFOAM/lnInclude` alone is ~2000 symlinks to headers already counted
    under their real paths. Left in, it inflates every "present" verdict and
    makes two forks look more alike than they are.
    """
    assert "lnInclude" in payload["exclude_dirs"]


def test_runtime_assembled_keys_are_flagged_not_dropped(payload):
    """A key the scan cannot see must report no-verdict, not absence.

    `executeInterval` is built as `prefix_ + "Interval"` and was one reading
    away from being retagged out of Foundation during item 9. Treating "no
    literal found" as "the fork does not read it" is the mistake this whole
    exercise exists to stop making.
    """
    flagged = set(payload["runtime_assembled"])
    assert "executeInterval" in flagged
    assert "executeControl" in flagged
    # writeControl/writeInterval are assembled the same way by the function
    # objects but Time reads them as plain literals too, so a scan does see
    # them; listing them would suppress a verdict that is available.
    assert "writeControl" not in flagged
    assert "writeInterval" not in flagged

    # The `<Model>Coeffs` family, which OpenFOAM builds as typeName + "Coeffs".
    # Derived from the key table rather than listed, so a family foamlore adds
    # later cannot start reporting as absent because a hand list went stale.
    keys = {k["key"] for d in payload["dictionaries"] for k in d["keys"]}
    model_coeffs = {n for n in keys if n.endswith("Coeffs")}
    assert len(model_coeffs) > 40, "the derivation found suspiciously few"

    # ...but NOT by suffix, and printCoeffs is the proof. It ends in Coeffs,
    # is not a model dictionary, and OpenFOAM reads it as a plain literal --
    # so suppressing it would discard a verdict that is genuinely available.
    # This is the counter-example that makes the rule an enumeration rather
    # than a pattern, and a scanner applying `endswith("Coeffs")` would be
    # wrong on exactly this key.
    assert "printCoeffs" in model_coeffs
    assert "printCoeffs" not in flagged
    assert "printCoeffs" in set(payload["structural_keys"])
    # refineMeshDict's globalCoeffs/patchLocalCoeffs/userCoeffs and
    # surfaceFeatureExtractDict's extractFrom*Coeffs end in Coeffs too but are
    # quoted literally (directions.C, surfaceFeatureExtract), so they are
    # measured.
    literal = {"globalCoeffs", "patchLocalCoeffs", "userCoeffs",
               "extractFromFileCoeffs", "extractFromSurfaceCoeffs"}
    assert literal <= model_coeffs
    assert not literal & flagged
    assert model_coeffs - {"printCoeffs"} - literal <= flagged

    # advectionDiffusionCoeffs is assembled the same way but is not a
    # <Model>Coeffs dictionary, so it is named rather than derived.
    assert "advectionDiffusionCoeffs" in flagged


def test_known_unseen_holds_only_symmetric_cases(payload):
    """A key unseen in one fork is the finding, not something to suppress.

    `known_unseen` exists so the oracle stops re-reporting keys already
    explained. Putting a one-fork case in it would hide exactly the asymmetry
    item 11 is looking for -- `pRefPoint` is unseen in OpenCFD and read by
    Foundation, and `advectionDiffusionCoeffs` is unseen in Foundation only.
    """
    known = set(payload["known_unseen"])
    flagged = set(payload["runtime_assembled"])
    assert "minFlatness" in known
    assert "advectionDiffusionCoeffs" not in known

    # minFlatness is the only entry, and the only genuine both-fork absence
    # this exercise produced -- every other symmetric absence was a missing
    # reader path. The pRef trio sat here or nowhere until 2026-09-08 and
    # belongs in runtime_assembled: findRefCell.C builds the key as
    # `field.name() + "RefCell"`, so it is unseeable rather than unread, and
    # the distinction is the one known_unseen exists to make.
    assert known == {"minFlatness"}
    for key in ("pRefCell", "pRefPoint", "pRefValue"):
        assert key not in known, f"{key} is unseeable, not unread"
        assert key in flagged


def test_structural_keys_are_flagged_not_dropped(payload):
    """FoDE's own structural keys stay in the map, marked rather than removed.

    foamlore asked for `printCoeffs` to be dropped as item 5's boundary. The
    same reasoning covers eleven keys, not one -- the whole skeleton of
    `constant/turbulenceProperties` -- so singling one out would be
    inconsistent either way it went.

    They are kept because item 5's mechanism does not reach here. What it
    forbids is foamlore *emitting a KeySchema* for a structural key, which
    would silently override the hand-written entry given `builtin.py`'s load
    order. The oracle emits a measured span that FoDE consumes into its own
    module, so no override is possible. Dropping them would instead leave 22
    hand-asserted `BOTH` claims unaudited forever, which is the thing item 11
    exists to end.
    """
    flagged = set(payload["structural_keys"])
    assert {"simulationType", "printCoeffs", "model", "delta"} <= flagged
    # Counted in the two turbulence files only: the flag is matched by name,
    # and another dictionary may use one of the names for something else
    # (decomposeParDict's hierarchical `delta`).
    covered = [k["key"] for d in payload["dictionaries"] for k in d["keys"]
               if k["key"] in flagged
               and d["file"] in ("constant/turbulenceProperties",
                                 "constant/momentumTransport")]
    assert len(covered) == 22, (
        f"expected the eleven structural keys across both turbulence "
        f"dictionaries, got {len(covered)}")


def test_no_generated_module_declares_a_structural_key(payload):
    """Item 5's guarantee, enforced here rather than intended.

    `structural_keys` is not only a hint to whoever reads the map. It is the
    list this test drives, which makes the field load-bearing on both sides:
    foamlore tags those spans so nothing downstream can turn one into a
    `KeySchema`, and FoDE checks that none ever arrives as one.

    The hazard is specific and has happened in the neighbourhood before. The
    registry merges every module's table per file and later modules win, and
    `schemas/builtin.py` loads the generated modules *after*
    `turbulence_structure`. So a generated `simulationType` would not collide
    with the hand-written entry, it would silently replace it. foamlore's
    generator hit the same shape once already: the laminar derived files had to
    be routed by measurement directory, because the alternative emitted
    `laminar.MaxwellCoeffs` over keys `turbulence_structure.py` owns and
    resolved in the generator's favour with nothing but a debug log to show for
    it.

    Nothing today violates this. The point is that nothing today *checks* it,
    and a future path from oracle output into a schema generator would reopen
    it.
    """
    structural = set(payload["structural_keys"])
    assert structural, "structural_keys is empty; the guard would be vacuous"

    offenders = []
    for path in sorted((ROOT / "schemas").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "GENERATED by foamlore" not in text:
            continue
        module = importlib.import_module(f"schemas.{path.stem}")
        tables = []
        if hasattr(module, "SCHEMAS"):
            tables.append(module.SCHEMAS)
        if hasattr(module, "build_schemas"):
            for target in ("turbulenceProperties", "momentumTransport"):
                tables.append(module.build_schemas(target))
        for table in tables:
            for table_key in table:
                bare = table_key.rsplit(".", 1)[-1]
                if bare in structural:
                    offenders.append(f"{path.name}: {table_key}")

    assert not offenders, (
        "a generated module declares a key turbulence_structure.py hand-owns. "
        "builtin.py loads generated modules last, so this silently overrides "
        "the hand-written entry rather than colliding with it:\n"
        + "\n".join(f"  {o}" for o in sorted(set(offenders))))


def test_alternative_groups_are_alternatives_as_readers(payload):
    """In any release, at most one member of a group reads this dictionary.

    That is the claim a group makes, and it is about *readers*, not about
    directories. An earlier version of this test asserted at most one member
    existed on disk, which is a different and stricter thing: Foundation ships
    both src/transportModels and src/twoPhaseModels at v8 and v9, while the VoF
    controls live in exactly one of them. The directory test passed anyway,
    because the two trees checked here (v12 and v2606) happen to be releases
    where the pair does not coexist -- a guard passing for the wrong reason,
    which is worse than one that fails.

    So the property is measured: for each release, count members that
    contribute at least one of this dictionary's keys. Two contributing
    members would mean the reader is split across both, and grouping them
    would let a consumer treat one as sufficient.
    """
    trees = [t for t in CANDIDATE_TREES if t.is_dir()]
    if not trees:
        pytest.skip("no OpenFOAM source tree on this machine")

    literal = re.compile(r'"([^"\\\n]{1,80})"')
    block, line = re.compile(r"/\*.*?\*/", re.S), re.compile(r"//[^\n]*")

    def contributes(tree, path, keys):
        base = tree / path
        if not base.is_dir():
            return False
        for f in base.rglob("*"):
            if f.suffix not in (".C", ".H") or not f.is_file():
                continue
            try:
                text = f.read_text(errors="ignore")
            except OSError:
                continue
            if keys & set(literal.findall(line.sub("", block.sub("", text)))):
                return True
        return False

    groups = [(d["file"], fork, entry, {k["key"] for k in d["keys"]})
              for d in payload["dictionaries"]
              for fork, paths in d["readers"].items()
              for entry in paths if isinstance(entry, list)]
    assert groups, "no alternative groups; this guard would be vacuous"

    for where, fork, group, keys in groups:
        for tree in trees:
            live = [p for p in group if contributes(tree, p, keys)]
            assert len(live) <= 1, (
                f"{where} [{fork}]: in {tree.name}, {live} all read this "
                "dictionary, so they are not alternatives -- grouping them "
                "lets a consumer stop at the first and miss the rest")


def test_the_map_declares_what_its_verdicts_may_be_used_for(payload):
    """A two-release verdict set cannot produce a `supported_in` value.

    This is the constraint that invalidates output rather than misreading it,
    so it is declared in the artifact rather than left to whoever consumes it.
    Pinning one release per fork is right for cross-checking two independent
    implementations -- a disagreement then means a measurement error rather
    than a release difference -- and wrong for publishing a tag.

    `functions.mode` is the case that proved it. Measured on foundation-12
    against opencfd-v2606 it reads OpenCFD-only, which is a clean, plausible
    fork split. Foundation ships `fieldMinMax` reading
    `lookupOrDefault<word>("mode", "magnitude")` at v7 and v8 and drops the
    model at v9, so the true answer is a span. Taking the pinned pair's
    verdict would have replaced one wrong tag with another and given it a
    measurement's authority, which is the specific harm item 11 exists to
    prevent -- nothing downstream questions a measurement.

    Cross-check on two, publish from nineteen.
    """
    assert payload["verdicts_publishable_from"] == "all_releases"


def test_reader_paths_exist_in_a_real_tree(payload):
    """A path no release has is a silent 'both forks dropped this dictionary'.

    Only paths that could belong to the available tree's fork are checked, and
    a path is required to exist in *some* tree rather than all of them: the
    map deliberately names both spellings where a fork moved a subtree, so
    `src/MomentumTransportModels` and `src/TurbulenceModels` are each correct
    for a different release.
    """
    trees = [t for t in CANDIDATE_TREES if t.is_dir()]
    if not trees:
        pytest.skip("no OpenFOAM source tree on this machine")

    missing = []
    for d in payload["dictionaries"]:
        for fork, paths in d["readers"].items():
            for entry in paths:
                # For a group it is the group that must exist somewhere, not
                # every member: the members are alternatives across a rename,
                # so a release has one of them by construction.
                # A bounded entry may name releases no local tree is (OpenCFD
                # v2112's src/meshTools/coordinate); test_bounds_hold_in_every_
                # release checks it against all nineteen instead.
                if isinstance(entry, dict) and {"first", "last"} & set(entry):
                    continue
                group = entry if isinstance(entry, list) else [_path_of(entry)]
                if not any((t / p).is_dir() for t in trees for p in group):
                    missing.append(f"{d['file']} [{fork}]: {entry}")
    assert not missing, (
        "reader path(s) found in none of "
        + ", ".join(t.name for t in trees)
        + " — a path that exists nowhere yields UNSEEN for every key in that "
        "dictionary, which reads as the fork dropping it:\n"
        + "\n".join(f"  {m}" for m in missing))


def _ls_dirs(release):
    out = subprocess.run(
        ["git", "-C", str(FOAMLORE_SOURCES / release), "ls-tree", "-r", "-d",
         "--name-only", "HEAD", "src", "applications"],
        capture_output=True, text=True, check=True).stdout
    return set(out.split())


def test_bounds_hold_in_every_release(payload):
    """Every bound checked against all nineteen pinned releases.

    The two claims a bound makes are what foamlore relies on, so they are
    checked against the same pinned commits it scans, when that checkout is
    on this machine: inside its bounds a reader exists (outside, a missing
    one is no hole -- that is the point of the bound); a `read_by` witness
    exists in exactly the releases it bounds; and outside a `read_by` span the
    file's own name appears nowhere in src/ or applications/ -- the negative
    control that refuted `turbulenceProperties`' first draft, which
    Foundation 8-14 still read as a fallback.
    """
    if not FOAMLORE_SOURCES.is_dir():
        pytest.skip("foamlore's pinned checkouts are not on this machine")
    dirs = {r: _ls_dirs(r) for rels in RELEASES.values() for r in rels}
    problems = []
    for d in payload["dictionaries"]:
        where, base = d["file"], d["file"].split("/")[1]
        read_by = d.get("read_by", {})
        for fork, rels in RELEASES.items():
            claim = read_by.get(fork, {})
            reading = [] if claim is None else _span(fork, claim)
            if claim:
                for r in rels:
                    if (claim["witness"] in dirs[r]) != (r in reading):
                        problems.append(f"{where} [{fork}] witness at {r}")
            for r in (r for r in rels if r not in reading):
                hit = subprocess.run(
                    ["git", "-C", str(FOAMLORE_SOURCES / r), "grep", "-n",
                     f'"{base}"', "HEAD", "--", "src", "applications"],
                    capture_output=True, text=True).stdout.strip()
                if hit:
                    problems.append(f"{where} [{fork}] read at {r}: "
                                    + hit.splitlines()[0])
            entries = d["readers"].get(fork, d["readers"].get("*", []))
            for r in reading:
                for e in entries:
                    if isinstance(e, list):
                        ok = any(p in dirs[r] for p in e)
                    elif isinstance(e, dict):
                        ok = r not in _span(fork, e) or e["path"] in dirs[r]
                    else:
                        ok = e in dirs[r]
                    if not ok:
                        problems.append(f"{where} [{fork}] {e} missing at {r}")
    assert not problems, "\n".join(problems)


#: The dictionaries whose spans foamlore published before `shared` existed.
_FIRST_SEVEN = {
    "system/controlDict", "system/fvSchemes", "system/fvSolution",
    "system/blockMeshDict", "system/snappyHexMeshDict",
    "constant/turbulenceProperties", "constant/momentumTransport",
}


def test_shared_marks_only_the_unpublished_dictionaries(payload):
    """`shared` is per dictionary, and the first seven carry none of it.

    Their spans were published without the flag; marking a path shared there
    would refuse spans that already stand. searchableSurfaces is the case that
    shows why the flag cannot be global: shared in setFieldsDict, the subject
    in snappyHexMeshDict.
    """
    def shared_paths(d):
        return {e["path"] for paths in d["readers"].values() for e in paths
                if isinstance(e, dict) and e.get("shared")}

    by_file = {d["file"]: d for d in payload["dictionaries"]}
    for f in _FIRST_SEVEN:
        assert not shared_paths(by_file[f]), f
    assert "src/meshTools/searchableSurfaces" in shared_paths(
        by_file["system/setFieldsDict"])
    assert "src/meshTools/searchableSurfaces" in {
        e for paths in by_file["system/snappyHexMeshDict"]["readers"].values()
        for e in paths if isinstance(e, str)}


def test_a_library_handed_the_dictionary_is_a_plain_reader(payload):
    """`shared` is for a library that reads other files under the same words.

    createPatch and createBaffles hand their patch dictionary to
    polyPatch::New, so the patch classes read *its* keys: a plain reader.
    The rest of OpenFOAM/meshes is not -- polyMesh reads `owner` and
    `neighbour` as mesh files, which createBafflesDict also spells -- so the
    whole directory is named nowhere, shared or not, in either dictionary.
    Likewise cfdTools for fvConstraints: general/fvConstraints reads the
    file, MRFZone's `axis` and the porosity models' `rho` are other files'.
    And snappyHexMesh for meshQualityDict: every quote of one of its keys
    there reads snappy's meshQualityControls, which the file is included in.
    """
    by_file = {d["file"]: d for d in payload["dictionaries"]}
    for f in ("system/createPatchDict", "system/createBafflesDict",
              "system/fvConstraints", "system/meshQualityDict"):
        for fork, paths in by_file[f]["readers"].items():
            names = {e if isinstance(e, str) else e["path"]
                     for e in paths if not isinstance(e, list)}
            assert not any(isinstance(e, dict) and e.get("shared")
                           for e in paths), (f, fork)
            assert "src/OpenFOAM/meshes" not in names, (f, fork)
            assert "src/finiteVolume/cfdTools" not in names, (f, fork)
    for fork in ("foundation", "opencfd"):
        assert "src/OpenFOAM/meshes/polyMesh/polyPatches" in by_file[
            "system/createBafflesDict"]["readers"][fork]


def test_per_dictionary_runtime_assembled_names_its_own_keys(payload):
    """A dictionary's own `runtime_assembled` list scopes the suppression.

    decomposeParDict's Foundation 14 `<method> { … }` dictionaries are named
    by `typeOrEmptyDict(methodType)`; `simple` and `scotch` are TypeName
    literals everywhere. Scoped, because a global entry would suppress the
    same word as a plain key of another file. Every name must be a key of
    that dictionary, and none may repeat the global list.
    """
    glob = set(payload["runtime_assembled"])
    seen = False
    for d in payload["dictionaries"]:
        names = d.get("runtime_assembled")
        if names is None:
            continue
        seen = True
        assert names == sorted(set(names)), d["file"]
        keys = {k["key"] for k in d["keys"]}
        assert set(names) <= keys, (d["file"], set(names) - keys)
        assert not set(names) & glob, (d["file"], set(names) & glob)
    assert seen
    dp = next(d for d in payload["dictionaries"]
              if d["file"] == "system/decomposeParDict")
    assert {"simple", "scotch", "hierarchical"} <= set(dp["runtime_assembled"])
    assert "roots" not in dp["runtime_assembled"]
