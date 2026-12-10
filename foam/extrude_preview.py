# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""What an ``extrudeMeshDict`` will build, for the 3-D view -- Qt-free.

Two layers. ``plan_extrusion`` reads the dictionary: the model as the release
reads it (``foam/extrude_model.py``) and the faces it extrudes -- the source
patches of a case whose mesh comes from its ``blockMeshDict`` (this case or a
sibling named by ``sourceCase``), or, for ``constructFrom surface``, just the
surface file's path, which the UI reads (pyvista) and hands back as a
``Patch``. ``build_shape`` then moves the faces the way the model moves each
point and returns the outline to draw, plus the glyphs that say how: the axis
and the swept arc of a sector model, the direction of a linear one.

The point formulas are each model's ``operator()`` in both forks (identical
for the models drawn here): ``linearNormal``/``plane`` move a point
``thickness`` along the patch point normal, ``linearDirection`` along
``direction``, ``linearRadial`` to radius ``R`` from the origin, and the
sector models rotate it about ``axis`` through the axis point by ``angle`` --
from ``-angle/2`` to ``+angle/2`` when there is a single layer, as ``wedge``
always has. The layer spacing does not change the outline, so it is ignored.
Not drawn: the ``Function1``-radius models (``radial``, ``sphericalRadial``,
``cylindricalRadial``), ``sigmaRadial``, ``polyline``, ``offsetSurface`` and
``path``.

What is drawn is the blocks as written: a blockMeshDict's curved edges and
projections are not followed, and a source case meshed further by
snappyHexMesh is not drawn at all, its patches being no longer those of the
blockMeshDict.
"""
from __future__ import annotations

import math
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from foam import extrude_model as em
from foam.block_mesh_extractor import extract_block_mesh_data
from foam.include_expand import expand_includes
from foam.nodes import FoamNode
from foam.parser import parse_or_none
from foam.tree_utils import find_child, resolve_scalar, resolve_vector
from foam.utils import compile_case_pattern, is_text_only, read_foam_file, resolve_optionally_gzipped

Vec = tuple[float, float, float]
ReadText = Callable[[str], "str | None"]

# Why nothing is swept. Codes; ``ui/`` words them.
NO_SOURCE = "no_source"              # sourceCase/surface not followed, or no blockMeshDict
SNAPPY_SOURCE = "snappy_source"      # the source case is meshed further by snappyHexMesh
NO_PATCH = "no_patch"                # none of sourcePatches is in the blockMeshDict
MODEL_NOT_DRAWN = "model_not_drawn"  # a model this module does not move points for
SETTINGS_UNREAD = "settings_unread"  # a setting the model needs could not be resolved
RELEASE_UNREAD = "release_unread"    # the release does not read the settings as written
MESH_MOVED = "mesh_moved"            # a script moves the mesh between blockMesh and extrudeMesh

DRAWN_MODELS = frozenset({
    "linearNormal", "plane", "linearDirection", "linearRadial",
    "sector", "wedge", "cyclicSector",
})
_SECTORS = frozenset({"sector", "wedge", "cyclicSector"})
_LINEAR = frozenset({"linearNormal", "plane", "linearDirection"})
# Far above any blockMeshDict; the same limit foam/related_mesh.py uses.
MAX_BYTES = 1_000_000
# One side quad per this many degrees of a sector sweep.
_ARC_STEP_DEG = 5.0
# Utilities that move a mesh: run before extrudeMesh, the blockMeshDict's
# patch is no longer the one extruded (the aerofoil tutorials flatten theirs
# with transformPoints "scale=(1 0 1)" first).
_MESH_MOVERS_RE = re.compile(r"\b(transformPoints|rotateMesh|mirrorMesh|moveMesh)\b")
_EXTRUDE_RE = re.compile(r"\bextrudeMesh\b")
_MAX_SCRIPT_BYTES = 256 * 1024
# How far the patch's normals must agree (length of their mean) for one
# arrow to stand for a linearNormal extrusion.
_ARROW_AGREEMENT = 0.5
# A surface larger than this is not swept (a mesh this size is a result).
MAX_SURFACE_FACES = 200_000
# Layouts tried, in order, when the installation is unknown: the newest first,
# since a dictionary written for an older release is read by a newer one too
# often enough, and the first that reads the file without a problem wins.
_LAYOUTS = (
    (em.FORK_FOUNDATION, math.inf), (em.FORK_FOUNDATION, 13.0),
    (em.FORK_FOUNDATION, 12.0), (em.FORK_OPENCFD, 2606.0),
)


@dataclass
class Patch:
    """Faces to extrude: polygons over ``points``, normals facing the extrusion."""

    points: list[Vec]
    faces: list[list[int]]


@dataclass
class Params:
    """The numbers a drawn model moves a point by (only its own are set)."""

    n_layers: int = 1
    thickness: float = 0.0
    direction: Vec = (0.0, 0.0, 0.0)      # unit
    R: float = 0.0
    r_surface: float = -1.0               # linearRadial's Rsurface; < 0: |point|
    axis_pt: Vec = (0.0, 0.0, 0.0)
    axis: Vec = (0.0, 0.0, 1.0)           # unit
    angle: float = 0.0                    # radians


@dataclass
class ExtrudePlan:
    """What ``plan_extrusion`` learnt; ``patch`` may be filled in afterwards."""

    model: str
    construct_from: str                       # patch / mesh / surface
    source_patches: list[str]
    flip: bool
    params: Params | None = None             # None: the model is not drawn
    patch: Patch | None = None
    surface_file: str | None = None           # constructFrom surface: for the UI to read
    reason: str = ""                          # why patch is None, when it is


@dataclass
class ExtrudeShape:
    """One extrudeMeshDict's drawing. ``label``/``kind``/``source_file`` mirror
    ``foam/shapes.SourceShape`` so the panel's overlay menu takes it as a row."""

    label: str
    kind: str
    source_file: str = ""
    # The swept volume's outline: the source faces, the far faces, and the
    # sides along the patch's open edges, as polygons over ``points``.
    points: list[Vec] = field(default_factory=list)
    faces: list[list[int]] = field(default_factory=list)
    source_faces: list[list[int]] = field(default_factory=list)  # into ``points``
    axis: tuple[Vec, Vec] | None = None        # segment end points
    arc: list[Vec] = field(default_factory=list)
    arrow: tuple[Vec, Vec] | None = None       # tail, tip
    reason: str = ""                           # why nothing is swept

    @property
    def drawable(self) -> bool:
        return bool(self.faces or self.axis or self.arrow)


@dataclass
class ExtrudeData:
    shapes: list[ExtrudeShape] = field(default_factory=list)
    non_geometric: list[ExtrudeShape] = field(default_factory=list)


# ── vectors ─────────────────────────────────────────────────────────────────

def _add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a: Vec) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Vec) -> Vec | None:
    n = _norm(a)
    return None if n < 1e-300 else _mul(a, 1.0 / n)


def _centroid(points: Sequence[Vec]) -> Vec:
    n = len(points) or 1
    return (sum(p[0] for p in points) / n, sum(p[1] for p in points) / n,
            sum(p[2] for p in points) / n)


def _face_normal(points: Sequence[Vec], face: Sequence[int]) -> Vec:
    """Newell's area vector: right-hand rule over the face's vertex order."""
    nx = ny = nz = 0.0
    for i, a in enumerate(face):
        p, q = points[a], points[face[(i + 1) % len(face)]]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return (nx, ny, nz)


def point_normals(patch: Patch) -> list[Vec]:
    """Each point's normal: the sum of its faces' unit normals, normalised
    (``PatchTools::pointNormals``)."""
    sums: list[Vec] = [(0.0, 0.0, 0.0)] * len(patch.points)
    for face in patch.faces:
        n = _unit(_face_normal(patch.points, face))
        if n is None:
            continue
        for i in face:
            sums[i] = _add(sums[i], n)
    return [_unit(s) or (0.0, 0.0, 0.0) for s in sums]


def _rotate(p: Vec, origin: Vec, axis: Vec, angle: float) -> Vec:
    """*p* turned by *angle* (radians, right-handed) about *axis* through *origin*."""
    d = _sub(p, origin)
    along = _mul(axis, _dot(axis, d))
    radial = _sub(d, along)
    turned = _add(_mul(radial, math.cos(angle)), _mul(_cross(axis, radial), math.sin(angle)))
    return _add(_add(origin, along), turned)


# ── reading the dictionary ──────────────────────────────────────────────────

def resolve_any(
    root: FoamNode, fork: str | None = None, version: float | None = None
) -> em.ExtrudeModel | None:
    """The model as *fork*/*version* reads it, or -- unknown -- as the first
    release layout that reads the file without a problem (else the first)."""
    if fork is not None and version is not None:
        return em.resolve(root, fork, version)
    first = None
    for f, v in _LAYOUTS:
        model = em.resolve(root, f, v)
        if model is None:
            return None
        if not model.problems:
            return model
        first = first or model
    return first


def _text_value(node: FoamNode | None) -> str | None:
    if node is None or node.node_type == "dictionary" or node.value is None:
        return None
    return str(node.value).strip().strip('"').strip()


def _words(node: FoamNode | None) -> list[str]:
    text = _text_value(node)
    if text is None:
        return []
    return [w.strip('"') for w in re.findall(r'"[^"]*"|[^\s()]+', text.strip("()"))]


def _bool(node: FoamNode | None) -> bool:
    return (_text_value(node) or "").lower() in ("true", "yes", "on", "y", "t", "1")


def expand_case_path(text: str, case_dir: Path) -> Path | None:
    """*text* (a ``sourceCase``/``surface`` value) as a path, or None when it
    names a variable this cannot know."""
    for token, value in (
        ("<case>", case_dir), ("<constant>", case_dir / "constant"),
        ("<system>", case_dir / "system"),
        ("${FOAM_CASE}", case_dir), ("$FOAM_CASE", case_dir),
    ):
        if text.startswith(token):
            rest = text[len(token):].lstrip("/")
            text = str(value / rest) if rest else str(value)
            break
    if "$" in text or "<" in text or text.startswith("~"):
        return None
    path = Path(text)
    return path if path.is_absolute() else case_dir / path


def _params(model: em.ExtrudeModel, var_map: dict[str, str]) -> Params | None:
    """The numbers *model* needs to move a point, or None when one cannot be read."""
    out = Params(n_layers=model.n_layers)

    def scalar(key: str) -> float | None:
        node = model.value(key)
        return resolve_scalar(node, var_map) if node is not None else None

    def vector(*keys: str) -> Vec | None:
        for key in keys:
            node = model.value(key)
            if node is not None:
                v = resolve_vector(node, var_map)
                return (float(v[0]), float(v[1]), float(v[2])) if v is not None and len(v) == 3 else None
        return None

    if model.type in ("linearNormal", "plane", "linearDirection"):
        t = scalar("thickness")
        if t is None:
            return None
        out.thickness = t
        if model.type == "linearDirection":
            d = vector("direction")
            u = _unit(d) if d is not None else None
            if u is None:
                return None
            out.direction = u
    elif model.type == "linearRadial":
        r = scalar("R")
        if r is None:
            return None
        out.R = r
        rs = scalar("Rsurface")
        out.r_surface = rs if rs is not None else -1.0
    elif model.type in _SECTORS:
        pt = vector("axisPt", "point")
        ax = vector("axis")
        angle = scalar("angle")
        u = _unit(ax) if ax is not None else None
        if pt is None or u is None or angle is None:
            return None
        out.axis_pt, out.axis, out.angle = pt, u, math.radians(angle)
    return out


def plan_extrusion(
    root: FoamNode,
    case_dir: str | os.PathLike[str] | None,
    *,
    fork: str | None = None,
    version: float | None = None,
    etc_dirs: tuple[Path, ...] = (),
    read_text: ReadText | None = None,
) -> ExtrudePlan | None:
    """What *root* extrudes and how, or None when it names no model at all."""
    model = resolve_any(root, fork, version)
    if model is None:
        return None
    from foam.var_resolver import build_var_map

    construct = _text_value(find_child(root, "constructFrom")) or "patch"
    plan = ExtrudePlan(
        model=model.type,
        construct_from=construct,
        source_patches=_words(find_child(root, "sourcePatches")),
        flip=_bool(find_child(root, "flipNormals")),
    )
    if model.type not in DRAWN_MODELS:
        plan.reason = MODEL_NOT_DRAWN
        return plan
    params = _params(model, build_var_map(root))
    if params is None:
        # A problem Check Case reports is the better explanation, when there is one.
        plan.reason = RELEASE_UNREAD if model.problems else SETTINGS_UNREAD
        return plan
    plan.params = params
    if case_dir is None:
        plan.reason = NO_SOURCE
        return plan
    case = Path(case_dir)
    if construct == "surface":
        text = _text_value(find_child(root, "surface"))
        path = expand_case_path(text, case) if text else None
        found = resolve_optionally_gzipped(path) if path is not None else None
        if found is None:
            plan.reason = NO_SOURCE
        else:
            plan.surface_file = str(found)
        return plan
    text = _text_value(find_child(root, "sourceCase")) or "<case>"
    source = expand_case_path(text, case)
    if source is None:
        plan.reason = NO_SOURCE
        return plan
    if _moved_before_extrude(case, source):
        plan.reason = MESH_MOVED
        return plan
    plan.patch, plan.reason = block_mesh_patch(
        source, plan.source_patches, etc_dirs=etc_dirs, read_text=read_text
    )
    if plan.patch is not None and plan.flip:
        plan.patch = Patch(plan.patch.points, [f[::-1] for f in plan.patch.faces])
    return plan


def _scripts(case: Path) -> list[str]:
    out = []
    for path in sorted(case.glob("All*")):
        try:
            if path.is_file() and path.stat().st_size <= _MAX_SCRIPT_BYTES:
                out.append(path.read_text(errors="replace"))
        except OSError:
            continue
    return out


def _moved_before_extrude(case: Path, source: Path) -> bool:
    """Whether a script moves the source mesh before extrudeMesh runs: in the
    extruding case's scripts, a mover ahead of extrudeMesh; in another source
    case's, a mover anywhere (that case is meshed before it is read)."""
    for text in _scripts(case):
        mover = _MESH_MOVERS_RE.search(text)
        extrude = _EXTRUDE_RE.search(text)
        if mover is not None and (extrude is None or mover.start() < extrude.start()):
            return True
    try:
        same = source.resolve() == case.resolve()
    except OSError:
        same = False
    return not same and any(_MESH_MOVERS_RE.search(t) for t in _scripts(source))


# ── the source patch ────────────────────────────────────────────────────────

def block_mesh_patch(
    case_dir: Path,
    names: Sequence[str],
    *,
    etc_dirs: tuple[Path, ...] = (),
    read_text: ReadText | None = None,
) -> tuple[Patch | None, str]:
    """The faces of patches *names* in *case_dir*'s blockMeshDict, facing out
    of their blocks -- the way a mesh's boundary faces face -- and a reason
    code when there are none."""
    if (case_dir / "system" / "snappyHexMeshDict").is_file():
        return None, SNAPPY_SOURCE
    path = case_dir / "system" / "blockMeshDict"
    try:
        text = read_text(str(path)) if read_text is not None else None
        if text is None:
            if not path.is_file() or path.stat().st_size > MAX_BYTES:
                return None, NO_SOURCE
            text = read_foam_file(str(path))
        if is_text_only(text, str(path)):
            return None, NO_SOURCE
        root = parse_or_none(text)
        if root is None:
            return None, NO_SOURCE
        root = expand_includes(
            root, source_file=path, case_dir=case_dir, etc_dirs=etc_dirs
        ).root
        data = extract_block_mesh_data(root)
    except Exception:
        return None, NO_SOURCE
    if data is None or not data.vertices:
        return None, NO_SOURCE
    patterns = [_name_matcher(n) for n in names]
    faces: list[list[int]] = []
    count = len(data.vertices)
    for name, (_type, patch_faces) in data.boundary_faces.items():
        if any(m(name) for m in patterns):
            faces += [f for f in patch_faces if f and all(0 <= i < count for i in f)]
    default = find_child(root, "defaultPatch")
    default_name = _text_value(find_child(default, "name")) if default is not None else None
    if any(m(default_name or "defaultFaces") for m in patterns):
        faces += data.default_faces
    if not faces:
        return None, NO_PATCH
    points = [(float(v[0]), float(v[1]), float(v[2])) for v in data.vertices]
    return Patch(points, [_outward(points, f, data.hex_blocks) for f in faces]), ""


def _name_matcher(name: str) -> Callable[[str], bool]:
    """A ``sourcePatches`` entry: a name, or a quoted regular expression."""
    if re.fullmatch(r"\w+", name):
        return lambda n: n == name
    rx = compile_case_pattern(name)
    if rx is None:
        return lambda n: n == name
    return lambda n: rx.fullmatch(n) is not None


def _outward(points: Sequence[Vec], face: list[int], blocks: Sequence[Sequence[int]]) -> list[int]:
    """*face* ordered to face away from the block it bounds."""
    members = set(face)
    for block in blocks:
        if members <= set(block) and all(0 <= i < len(points) for i in block):
            centre = _centroid([points[i] for i in block])
            outward = _sub(_centroid([points[i] for i in face]), centre)
            if _dot(_face_normal(points, face), outward) < 0:
                return face[::-1]
            break
    return list(face)


def surface_patch(
    points: Sequence[Sequence[float]], faces: Sequence[Sequence[int]], flip: bool
) -> Patch | None:
    """A read surface (``constructFrom surface``) as a Patch, its own winding kept."""
    if not faces or len(faces) > MAX_SURFACE_FACES:
        return None
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
    out = [list(f)[::-1] if flip else list(f) for f in faces if len(f) >= 3]
    return Patch(pts, out) if out else None


# ── the sweep ───────────────────────────────────────────────────────────────

def _mover(plan: ExtrudePlan) -> tuple[Callable[[Vec, Vec, float], Vec], int] | None:
    """``place(point, normal, fraction)`` for the model, and the steps to draw."""
    p = plan.params
    m = plan.model
    if p is None:
        return None
    if m in ("linearNormal", "plane"):
        t = p.thickness
        return (lambda x, n, f: _add(x, _mul(n, t * f))), 1
    if m == "linearDirection":
        t, d = p.thickness, p.direction
        return (lambda x, n, f: _add(x, _mul(d, t * f))), 1
    if m == "linearRadial":
        big_r, r_surface = p.R, p.r_surface

        def radial(x: Vec, n: Vec, f: float) -> Vec:
            rs = _norm(x)
            if rs < 1e-300:
                return x
            start = r_surface if r_surface >= 0 else rs
            return _mul(x, (start + (big_r - start) * f) / rs)
        return radial, 1
    if m in _SECTORS:
        origin, axis, angle = p.axis_pt, p.axis, p.angle
        single = m == "wedge" or p.n_layers == 1
        start = -angle / 2 if single else 0.0
        steps = max(1, math.ceil(abs(math.degrees(angle)) / _ARC_STEP_DEG))
        return (lambda x, n, f: _rotate(x, origin, axis, start + angle * f)), steps
    return None


def _open_edges(faces: Sequence[Sequence[int]]) -> list[tuple[int, int]]:
    """Edges used by one face only, in that face's direction."""
    seen: dict[tuple[int, int], tuple[int, int] | None] = {}
    for face in faces:
        for i, a in enumerate(face):
            b = face[(i + 1) % len(face)]
            key = (a, b) if a < b else (b, a)
            seen[key] = None if key in seen else (a, b)
    return [e for e in seen.values() if e is not None]


def build_shape(plan: ExtrudePlan, label: str) -> ExtrudeShape:
    """The outline and glyphs *plan* draws (``drawable`` False: nothing)."""
    shape = ExtrudeShape(label=label, kind=plan.model, reason=plan.reason)
    mover = _mover(plan)
    patch = plan.patch
    if mover is not None and patch is not None and patch.faces:
        place, steps = mover
        used = sorted({i for f in patch.faces for i in f})
        normals = point_normals(patch)
        index: dict[tuple[int, int], int] = {}
        points: list[Vec] = []
        for s in range(steps + 1):
            frac = s / steps
            for i in used:
                index[(s, i)] = len(points)
                points.append(place(patch.points[i], normals[i], frac))
        shape.points = points
        shape.source_faces = [[index[(0, i)] for i in f] for f in patch.faces]
        far = [[index[(steps, i)] for i in f] for f in patch.faces]
        sides = [
            [index[(s, a)], index[(s, b)], index[(s + 1, b)], index[(s + 1, a)]]
            for a, b in _open_edges(patch.faces) for s in range(steps)
        ]
        shape.faces = shape.source_faces + far + sides
    elif patch is None and plan.surface_file is None and not shape.reason:
        shape.reason = NO_SOURCE
    _add_glyphs(shape, plan, mover)
    return shape


def _add_glyphs(
    shape: ExtrudeShape, plan: ExtrudePlan,
    mover: tuple[Callable[[Vec, Vec, float], Vec], int] | None,
) -> None:
    p = plan.params
    patch = plan.patch
    pts = [patch.points[i] for f in patch.faces for i in f] if patch is not None else []
    if plan.model in _SECTORS and p is not None:
        origin, axis = p.axis_pt, p.axis
        if pts:
            along = [_dot(_sub(q, origin), axis) for q in pts]
            lo, hi = min(along), max(along)
            radius = max(_norm(_sub(_sub(q, origin), _mul(axis, a))) for q, a in zip(pts, along))
            pad = 0.25 * max(hi - lo, radius, 1e-12)
            shape.axis = (_add(origin, _mul(axis, lo - pad)), _add(origin, _mul(axis, hi + pad)))
            if mover is not None:
                place, steps = mover
                centre = _centroid(pts)
                n = max(steps, 2) * 2
                shape.arc = [place(centre, (0.0, 0.0, 0.0), k / n) for k in range(n + 1)]
        else:
            # No patch to size it by: the axis point and a unit's length each way.
            shape.axis = (_sub(origin, axis), _add(origin, axis))
    elif plan.model in _LINEAR and p is not None and pts and mover is not None:
        place, _steps = mover
        centre = _centroid(pts)
        normals = point_normals(patch) if patch is not None else []
        used = sorted({i for f in patch.faces for i in f}) if patch is not None else []
        mean = _centroid([normals[i] for i in used]) if used else (0.0, 0.0, 0.0)
        if plan.model != "linearDirection" and _norm(mean) < _ARROW_AGREEMENT:
            return  # normals that disagree (a ring, a closed surface): no one direction
        shape.arrow = (centre, place(centre, _unit(mean) or (0.0, 0.0, 0.0), 1.0))


def extrude_label(plan: ExtrudePlan) -> str:
    """``wedge 5 deg (front)`` -- ASCII, since VTK draws the label too."""
    text = plan.model
    p = plan.params
    if p is not None and plan.model in _SECTORS:
        text += f" {math.degrees(p.angle):g} deg"
    elif p is not None and plan.model in _LINEAR:
        text += f" {p.thickness:g}"
    if plan.construct_from == "surface" and plan.surface_file:
        name = Path(plan.surface_file).name
        return f"{text} ({name[:-3] if name.endswith('.gz') else name})"
    if plan.source_patches:
        return f"{text} ({' '.join(plan.source_patches)})"
    return text


def signature(root: FoamNode) -> tuple:
    """What the drawing depends on in *root*, comparable by ``repr`` (Lesson
    Recording's "did the 3-D view change" test)."""
    def walk(node: FoamNode) -> tuple:
        return tuple(
            (c.name, str(c.value) if c.node_type != "dictionary" else walk(c))
            for c in node.children or [] if c.name != "FoamFile"
        )
    return walk(root)
