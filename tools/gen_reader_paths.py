#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Shinji NAKAGAWA
"""Emit `tools/fode-reader-paths.json`, FoDE's half of the version-tag oracle.

foamlore measures whether each fork reads a key; it cannot know *where to look*,
because which source subtree implements a dictionary's readers is FoDE's
knowledge — FoDE is the side that decided which dictionaries get a schema. This
script writes that map, in the `fode-reader-paths/v1` shape foamlore's
`HANDOFF.md` specifies, and fills the `keys` list from the live registry so the
two cannot drift.

See docs/foamlore-schema-spec.md item 11 for why the oracle exists at all. The
short version: 1,040 of FoDE's 1,130 hand-written `supported_in` claims are an
unaudited `BOTH`, and the instrument needed to audit them once is the same
instrument that would generate them correctly forever.

Two things this file is deliberately *not*:

- It is not derived from a directory listing. `READERS` below is hand-authored
  and reviewed, for the same reason foamlore declares `CENSUS_SUBTREES` rather
  than taking whatever a sparse checkout happens to hold: a map that reads
  itself off the disk cannot notice that the disk is wrong.
- It is not a complete list of every file that mentions a key. It is the set of
  subtrees whose absence of a key is *evidence*. Over-broad paths are the
  failure mode that makes the whole exercise useless — scanning all of `src`
  returns "present" for `type`, `scale` and `geometry` no matter who reads
  them.
- **A nested list is an alternative group** (`fode-reader-paths/v2`). A plain
  string is a path expected in every release; a nested list says *the reader is
  in one of these*, because upstream renamed or moved it and no release has
  more than one. `src/dynamicMesh/motionSmoother` and `src/meshCheck` are the
  same Foundation reader either side of v12; `src/TurbulenceModels` and
  `src/MomentumTransportModels` either side of v8. Without the distinction a
  consumer must treat every declared path as required, so every release is
  blind on whichever half it does not have, and the strict refusal rule then
  discards answers that were otherwise clean -- seven of nineteen refusals at
  the time this was added. Note this is *not* release-qualification, which was
  proposed earlier and declined: a group names no release, so it does not go
  stale when upstream moves again, it just gains a member.
- **Historical homes are listed, release-qualification is not.** `readers` is
  declared per fork, but where a key is read is a fact per *release*, and
  subtrees move. The rule is to name the narrowest path that covers every home
  a reader has had across the measured releases -- widening to a parent where
  one exists, listing siblings where it does not -- rather than qualifying
  entries by release. Paths are declarative and a stale one costs nothing when
  another hits, whereas a partial span from a moving subtree is indistinguishable
  from a key that was added or dropped. That indistinguishability is why this
  matters more than it looks: `functions.mode` is a real drop and `MULESCorr`
  is a relocation, and they produce the same shape.
- **A reader may be bounded, and so may the file** (`fode-reader-paths/v3`).
  A reader entry may be `{"path": …, "first": …, "last": …}` (either bound
  optional, inclusive, foamlore's checkout names): inside the bounds its
  absence is a hole as usual, outside them it is neither scanned nor
  missed. That is for a reader that starts or stops while the file is still
  read and nothing replaces it under another name -- Foundation's cyclicAMI
  subtree ending at v10 under createPatchDict, and Foundation 13's
  setFieldsDict, read through both the topoSet sources and zoneGenerators,
  which a group (one reader per release) cannot say. A whole file that some
  releases do not read at all is `read_by` instead, a dictionary-level claim:
  bounding its paths would not do, because a reader's subtree may exist in
  releases that never read the file, and its literals would read as evidence
  there.
- **A reader may be shared** (`fode-reader-paths/v3.1`): `{"path": …,
  "shared": true}`, bounds optional, never inside a group. A shared path is a
  library that reads this dictionary's keys and other dictionaries' under the
  same words -- argList reads decomposeParDict's `roots` but its `"libs"` is
  the command-line option -- so a literal found *only* there is a candidate
  for a hand dismissal ("same key" or "different key", recorded on foamlore's
  side), not evidence on its own. A library that is handed a dictionary of
  the file and reads *its* keys is a plain reader, narrowed to the classes
  that do so: createPatchDict takes the patch classes and patchIdentifier,
  not the whole of OpenFOAM/meshes, whose polyMesh reads `owner` and
  `neighbour` as mesh files. Marked per dictionary: searchableSurfaces is
  shared in setFieldsDict, a plain reader in createBafflesDict (whose
  surface selection hands it a dictionary) and the subject in
  snappyHexMeshDict. Only the thirteen dictionaries added in v3 carry the
  flag; the first seven's spans were already published without it.
- **A dictionary may name its own runtime-assembled keys** (v3.1):
  `runtime_assembled`, a list on the dictionary's entry, means what the
  top-level list means -- built at run time, so a literal scan can neither
  see nor refute it -- scoped to that file, for words that are plain keys
  elsewhere. decomposeParDict's method names are the case: Foundation 14
  reads `<method> { … }` through `typeOrEmptyDict(methodType)`, and `simple`
  or `scotch` is only ever a TypeName literal.
- It does not chase a key into an individual solver. `fvSchemes`'s `fluxScheme`
  is read only by `rhoCentralFoam` (OpenCFD) and `shockFluid` (Foundation), and
  naming those directories would make the map brittle to a solver rename for no
  gain. A solver-specific key falls through to the shipped-dictionary scan,
  which is the second of the three evidence sources and finds it in the
  tutorials that set it.

Usage:
    python3 tools/gen_reader_paths.py            # write the JSON
    python3 tools/gen_reader_paths.py --check    # exit 1 if it is stale
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from schemas._base import (  # noqa: E402
    FOUNDATION_SERIES,
    OPENCFD_SERIES,
)

OUT = REPO_ROOT / "tools" / "fode-reader-paths.json"
SCHEMA = "fode-reader-paths/v3.1"

#: Case-relative dictionary path -> the hand-written module that schemas it.
#: Only hand-written modules appear: the generated ones already carry measured
#: tags and are not what item 11 is about.
MODULES = {
    "system/controlDict": "schemas.control_dict",
    "system/fvSchemes": "schemas.fv_schemes",
    "system/fvSolution": "schemas.fv_solution",
    "system/blockMeshDict": "schemas.block_mesh_dict",
    "system/snappyHexMeshDict": "schemas.snappy_hex_mesh_dict",
    "constant/turbulenceProperties": "schemas.turbulence_structure",
    "constant/momentumTransport": "schemas.turbulence_structure",
    # The thirteen added between v1.15 and v1.23 (foamlore HANDOFF, 2026-12-05).
    "system/decomposeParDict": "schemas.decompose_par_dict",
    "constant/g": "schemas.g",
    "system/topoSetDict": "schemas.topo_set_dict",
    "system/setFieldsDict": "schemas.set_fields_dict",
    "system/createPatchDict": "schemas.create_patch_dict",
    "system/createBafflesDict": "schemas.create_baffles_dict",
    "system/fvConstraints": "schemas.fv_constraints",
    "system/meshQualityDict": "schemas.mesh_quality_dict",
    "system/surfaceFeatureExtractDict": "schemas.surface_feature_extract_dict",
    "system/surfaceFeaturesDict": "schemas.surface_features_dict",
    "system/refineMeshDict": "schemas.refine_mesh_dict",
    "constant/regionProperties": "schemas.region_properties",
    "system/extrudeMeshDict": "schemas.extrude_mesh_dict",
}

#: Where each dictionary's keys are actually read, per fork. `"*"` is the
#: default and a fork key overrides it entirely (not merged), so a fork that
#: moved a subtree lists its own full set. A nested list is an alternative
#: group: at least one member is expected per release, not all of them.
#:
#: Derived by indexing every string literal in both forks' `src` and
#: `applications`, bucketing by subtree, and looking up each `BOTH` key — then
#: read and trimmed by hand. The counts in the comments are how many of that
#: dictionary's `BOTH` keys were found in that subtree, from
#: OpenFOAM-12 and openfoam2606.
#: Foundation's topoSet sources that live outside the main sources tree in
#: some releases: the field-based ones (fieldToCell, patchFluxToFace) moved to
#: finiteVolume at v10 and to src/fvTopoSetSources at v13, and the
#: badQuality ones sat with the mesh-quality code until v13 folded them into
#: src/topoSetSources. Each home is bounded rather than grouped because v7-v9
#: had no separate home for the field sources at all (they were in
#: src/meshTools/sets), so a group would be empty there. At v14 all of them are
#: inside applications/utilities/deprecated/topoSet, which topoSet's own group
#: names.
_FOUNDATION_SIDE_SOURCES: list = [
    {"path": "src/finiteVolume/sets",
     "first": "foundation-10", "last": "foundation-12"},
    {"path": "src/fvTopoSetSources",
     "first": "foundation-13", "last": "foundation-13"},
    {"path": "src/dynamicMesh/motionSmoother/badQualityToCell",
     "last": "foundation-11"},
    {"path": "src/dynamicMesh/motionSmoother/badQualityToFace",
     "last": "foundation-11"},
    {"path": "src/mesh/snappyHexMesh/motionSmoother/badQualityToCell",
     "first": "foundation-12", "last": "foundation-12"},
    {"path": "src/mesh/snappyHexMesh/motionSmoother/badQualityToFace",
     "first": "foundation-12", "last": "foundation-12"},
]
#: OpenCFD keeps the badQuality sources beside motionSmoother in every
#: release, and regionsToCell in the overset library.
_OPENCFD_SIDE_SOURCES: list = [
    "src/dynamicMesh/motionSmoother/badQualityToCell",
    "src/dynamicMesh/motionSmoother/badQualityToFace",
    "src/overset/regionsToCell",
]

#: What reads the patch dictionary createPatch and createBaffles hand to
#: polyPatch::New: the patch classes (type, matchTolerance, the cyclic
#: transform keys) and patchIdentifier (inGroups). Not the whole of
#: OpenFOAM/meshes, whose other directories read other files under the same
#: words.
_PATCH_INFO_READERS: list = [
    "src/OpenFOAM/meshes/polyMesh/polyPatches",
    "src/OpenFOAM/meshes/Identifiers/patch",
]

READERS: dict[str, dict[str, list]] = {
    "system/controlDict": {
        # Time itself owns startFrom/stopAt/deltaT/write*; the functionObjects
        # machinery owns the `functions {}` block, and the individual function
        # objects own their own keys. Three more owners sit outside all of
        # those and were missing until 2026-09-06: `fvOptions` is read by
        # fvModels.C and fvConstraints.C under cfdTools, `fileHandler` by
        # argList.C and fileOperation.C, and `graphFormat` by writeEk.C in the
        # randomProcesses library. All three had read as Foundation absences.
        "*": [
            "src/OpenFOAM/db/Time",
            "src/OpenFOAM/db/functionObjects",
            "src/OpenFOAM/db/dynamicLibrary",
            "src/OpenFOAM/global",
            "src/finiteVolume/cfdTools",
            "src/functionObjects",
            "src/sampling",
            "src/randomProcesses",
        ],
    },
    "system/fvSchemes": {
        # A real fork split, and the reason `readers` is keyed by fork at all:
        # Foundation reads the scheme selectors in finiteVolume alongside the
        # discretisation they configure, while OpenCFD moved the lookup out to
        # src/OpenFOAM/matrices/schemes. A single shared list would report
        # ddtSchemes, snGradSchemes, d2dt2Schemes and fluxRequired as unread by
        # OpenCFD -- four of the most basic keys in the file.
        "foundation": [
            "src/finiteVolume/finiteVolume",
            "src/finiteVolume/fvMesh",
            "src/finiteVolume/interpolation",
        ],
        "opencfd": [
            "src/OpenFOAM/matrices/schemes",
            "src/finiteVolume/finiteVolume",
            "src/finiteVolume/fvMesh",
            "src/finiteVolume/interpolation",
        ],
    },
    "system/fvSolution": {
        # Four owners, and the fork split is not the obvious one. The linear
        # solver settings are lduMatrix's, the PIMPLE/SIMPLE/PISO controls are
        # cfdTools', and `solvers` itself -- the primary block of the file --
        # is read by neither: solution.C in matrices/solution, the sibling of
        # lduMatrix, in both forks, along with relaxationFactors, cache, fields
        # and equations. Omitting it made the file's most load-bearing key read
        # as shipped-only in both forks, the minVol shape again.
        #
        # The remaining split runs *both ways*, because each fork moved a
        # different group out of cfdTools. Foundation keeps the dynamic-mesh
        # controls (checkMeshCourantNo, correctPhi, moveMeshOuterCorrectors)
        # there while OpenCFD reads them in dynamicFvMesh/include; OpenCFD
        # keeps the VoF controls (MULESCorr, nAlphaCorr, nAlphaSubCycles,
        # alphaApplyPrevCorr) there while Foundation reads them in
        # twoPhaseModels/VoF/alphaControls.H. A single "*" list therefore
        # favoured neither fork consistently -- it reported four keys as
        # Foundation-only and four as OpenCFD-only, an apparent fork
        # difference that was entirely a map difference.
        "foundation": [
            "src/OpenFOAM/matrices/lduMatrix",
            "src/OpenFOAM/matrices/solution",
            "src/finiteVolume/finiteVolume",
            "src/finiteVolume/cfdTools",
            # `src/twoPhaseModels`, not `src/twoPhaseModels/VoF`: a path is
            # declared per fork but is a fact per *release*, and Foundation
            # moved alphaControls.H three times -- cfdTools/general/include at
            # v7, twoPhaseModels/twoPhaseMixture/VoF at v8-v10,
            # twoPhaseModels/VoF at v11-v12. The narrow spelling covered two of
            # eight releases, so MULESCorr and its siblings read absent from
            # the other six, which is shaped exactly like a key that was added
            # or dropped. The parent covers every home the file has had and the
            # next move inside that tree, at a cost of 3 files to 78 -- still
            # negligible beside src/ at 8000. See "Historical homes" in the
            # module docstring.
            # A group, not two paths: the VoF controls are read in
            # transportModels/interfaceProperties at v7 and in twoPhaseModels
            # from v8. The two subtrees DO coexist at v8 and v9, but not as
            # readers of this file -- transportModels contributes none of its
            # keys there while twoPhaseModels contributes five -- so for this
            # dictionary they are alternatives, and listing them flat made
            # every release blind on whichever it lacked.
            ["src/twoPhaseModels", "src/transportModels"],
            # nLimiterIter is read in fvMatrices/solvers/MULES, in both forks
            # and every release. 15 files against finiteVolume/finiteVolume's
            # 180, so it is a narrow addition rather than a widening.
            "src/finiteVolume/fvMatrices",
            # scalarTransport.C reads MULESCorr, nSubCycles and nCorr from
            # `mesh_.solution().solverDict(fieldName_)` -- solution::solvers_
            # is `subDict("solvers")`, so that is fvSolution's own solvers
            # block, not the function object's dictionary. Library code in an
            # unmapped subtree, which the library-versus-solver rule says
            # belongs here. Missing it made MULESCorr and nAlphaCorr look
            # dropped at v13, and a retraction was needed after foamlore had
            # already built a finding on it. Declared for both forks: the
            # subtree exists in every release of each, and a path that
            # contributes nothing costs nothing.
            "src/functionObjects/solvers",
        ],
        "opencfd": [
            "src/OpenFOAM/matrices/lduMatrix",
            "src/OpenFOAM/matrices/solution",
            "src/finiteVolume/finiteVolume",
            "src/finiteVolume/cfdTools",
            "src/dynamicFvMesh",
            "src/functionObjects/solvers",
            # Both readers are OpenCFD's too, and adding them only to the
            # Foundation list was an asymmetry rather than a fork difference:
            # fvMatrices/solvers/MULES reads nLimiterIter in every release of
            # both forks, and interfaceProperties.C still reads cAlpha here
            # where Foundation moved it into the solver modules at v11.
            #
            # src/phaseSystemModels is deliberately NOT here. nAlphaCorr and
            # nAlphaSubCycles do have readers under it, but both keys already
            # resolve in the mapped paths, so it contributes nothing and would
            # add 1428 files of literals -- the polyTopoChange shape, where a
            # path that makes nothing new resolve can only make something
            # wrong resolve later.
            "src/finiteVolume/fvMatrices",
            "src/transportModels",
        ],
    },
    "system/blockMeshDict": {
        # Three readers, and the third is the cautionary one. blockMesh reads
        # the geometry; polyMesh owns the `boundary` entry types, which is why
        # `inGroups` is valid here while absent from src/mesh/blockMesh; and
        # the *application* reads `mergePatchPairs` -- in OpenCFD that is the
        # only place it appears, so a map naming src/mesh/blockMesh alone
        # would report a live key as unread by that fork. `meshes` rather than
        # `meshes/polyMesh` because `inGroups` is read in
        # meshes/Identifiers/patch/patchIdentifier.C.
        #
        # Foundation had its own list until 2026-12-05, adding
        # src/generic/genericPatches and src/polyTopoChange. Both exist from
        # Foundation 12 only and make no key of this file resolve in any
        # release, so all they did was make v7-v11 blind -- the only warnings
        # in foamlore's v3 sweep. Removed with foamlore's agreement.
        "*": [
            "src/mesh/blockMesh",
            "src/OpenFOAM/meshes",
            "src/meshTools/searchableSurfaces",
            "applications/utilities/mesh/generation/blockMesh",
        ],
    },
    "system/snappyHexMeshDict": {
        # Same shape as blockMeshDict, and the same trap: the *stages* --
        # castellatedMesh, snap, addLayers and their control sub-dictionaries --
        # are read by the application, not the library. Both forks agree here.
        # The library owns the controls inside each stage.
        #
        # meshQualityControls is a third owner again, and the forks disagree
        # about where it lives: OpenCFD reads minVol and its siblings in
        # motionSmoother, Foundation in meshCheck. Omitting those made minVol
        # read as unseen in *both* forks while every fork reads it and
        # tutorials set it -- a map gap presenting as a finding, which is the
        # failure mode this file's header warns about.
        # Foundation reads the mesh-quality controls in motionSmoother at
        # v7-v11 and in meshCheck from v12, so both are named; each is absent
        # from the releases the other serves. src/OpenFOAM/meshes covers two
        # more readers: Identifiers for inGroups -- the same correction
        # blockMeshDict needed -- and primitiveShapes/plane for planeType.
        #
        # Neither polyTopoChange path is here, and that is measured rather than
        # assumed. src/dynamicMesh/polyTopoChange contributes no key of this
        # file at any release, and src/polyTopoChange contributes exactly two:
        # `e1` and `e3`, matched in meshCut/directions/directions.C, which is
        # mesh-cut code and not snappy geometry. Foundation ships no
        # searchableRotatedBox in any release v7-v14, so those two are a
        # confirmed one-fork absence -- and declaring the path would have
        # turned a real finding into a false READ. Item 11 predicted this exact
        # pair as the radius1 shape before either side measured it.
        "foundation": [
            "src/mesh/snappyHexMesh",
            "src/meshTools/searchableSurfaces",
            "src/OpenFOAM/meshes",
            # One reader, renamed at v12. No release has both.
            ["src/dynamicMesh/motionSmoother", "src/meshCheck"],
            "applications/utilities/mesh/generation/snappyHexMesh",
        ],
        "opencfd": [
            "src/mesh/snappyHexMesh",
            "src/meshTools/searchableSurfaces",
            "src/OpenFOAM/meshes",
            "src/dynamicMesh/motionSmoother",
            "applications/utilities/mesh/generation/snappyHexMesh",
        ],
    },
    # Foundation renamed the subtree at OpenFOAM 8, which is the case the
    # per-fork keying exists for: one shared list would go stale on whichever
    # fork moved and then read as that fork dropping the dictionary.
    "constant/turbulenceProperties": {
        "foundation": [
            # One subtree, renamed at v8. No release has both.
            ["src/MomentumTransportModels/momentumTransportModels",
             "src/TurbulenceModels/turbulenceModels"],
        ],
        "opencfd": [
            "src/TurbulenceModels/turbulenceModels",
        ],
    },
    "constant/momentumTransport": {
        "foundation": [
            ["src/MomentumTransportModels/momentumTransportModels",
             "src/TurbulenceModels/turbulenceModels"],
        ],
        "opencfd": [
            "src/TurbulenceModels/turbulenceModels",
        ],
    },
    # ---- The thirteen added for v3. Each list was chosen by indexing every
    # string literal in src/ and applications/ of all nineteen releases,
    # following the candidate subtrees release by release, and keeping only
    # those that make a claimed key resolve that nothing narrower does.
    "system/decomposeParDict": {
        # The decomposition methods own most keys; argList reads
        # numberOfSubdomains/distributed/roots itself at start-up. Foundation
        # moved domainDecomposition out of the application into
        # src/parallel/parallel at v10, where `sets` is read from then on --
        # bounded rather than grouped with the application, which still reads
        # keys of its own after the move. argList is shared: it reads
        # numberOfSubdomains, distributed and roots from this file, but also
        # `libs` and the rest of the command line under the same words.
        "foundation": [
            "src/parallel/decompose",
            {"path": "src/OpenFOAM/global/argList", "shared": True},
            "applications/utilities/parallelProcessing/decomposePar",
            {"path": "src/parallel/parallel", "first": "foundation-10"},
        ],
        "opencfd": [
            "src/parallel/decompose",
            {"path": "src/OpenFOAM/global/argList", "shared": True},
            "applications/utilities/parallelProcessing/decomposePar",
        ],
    },
    "constant/g": {
        # UniformDimensionedField reads `dimensions` and `value`. Foundation
        # moved the class from OpenFOAM to finiteVolume at v14.
        "foundation": [
            ["src/OpenFOAM/fields/UniformDimensionedFields",
             "src/finiteVolume/fields/UniformDimensionedFields"],
        ],
        "opencfd": ["src/OpenFOAM/fields/UniformDimensionedFields"],
    },
    "system/topoSetDict": {
        # The application reads `actions`; each source reads its own keys.
        # Foundation 14 did NOT remove topoSet, whatever schemas/_base.py's
        # FOUNDATION_V7_V13 comment says: it moved application and sources
        # together to applications/utilities/deprecated/topoSet, which is
        # still built (`topoSet has been superseded by createZones and is now
        # deprecated.`, then the action runs -- verified 2026-12-05 on
        # /opt/openfoam14). The sources were src/meshTools/sets to v12 and
        # src/topoSetSources at v13. So no read_by bound, and two groups that
        # share their v14 member.
        "foundation": [
            ["src/meshTools/sets", "src/topoSetSources",
             "applications/utilities/deprecated/topoSet"],
            ["applications/utilities/mesh/manipulation/topoSet",
             "applications/utilities/deprecated/topoSet"],
            {"path": "src/meshTools/searchableSurfaces", "shared": True},
            *_FOUNDATION_SIDE_SOURCES,
        ],
        # OpenCFD renamed src/meshTools/sets to src/meshTools/topoSet at v2206.
        "opencfd": [
            ["src/meshTools/topoSet", "src/meshTools/sets"],
            "applications/utilities/mesh/manipulation/topoSet",
            {"path": "src/meshTools/searchableSurfaces", "shared": True},
            *_OPENCFD_SIDE_SOURCES,
        ],
    },
    "system/setFieldsDict": {
        # The `regions` form selects cells through the topoSet sources, the
        # `zones` form (Foundation 13 on) through zoneGenerators. Foundation 13
        # reads both forms and 14 only the second -- 14 still reads the file
        # but silently ignores `regions` (verified 2026-12-05) -- so the two
        # readers overlap at v13 and neither a group nor a plain path says it:
        # each is bounded. setFields does not link the deprecated topoSet
        # sources that survive in v14's topoSet application. The zone
        # generators' selector -- zoneGenerator::New reading `type` -- lives
        # in OpenFOAM/meshes/zoneGeneration, not beside the generators, and
        # the patch generators read patch/patches through
        # polyBoundaryMesh::patchSet(dict); that directory quotes no other
        # word in 13 or 14. The box generator reads min/max (and, in 14,
        # box) through boundBox's dictionary constructor (box.C:69-70).
        "foundation": [
            "applications/utilities/preProcessing/setFields",
            {"path": "src/meshTools/sets", "last": "foundation-12"},
            {"path": "src/topoSetSources",
             "first": "foundation-13", "last": "foundation-13"},
            {"path": "src/meshTools/zoneGenerators", "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/zoneGeneration",
             "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/polyMesh/polyBoundaryMesh",
             "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/boundBox", "first": "foundation-13"},
            {"path": "src/meshTools/searchableSurfaces", "shared": True},
            *_FOUNDATION_SIDE_SOURCES,
        ],
        "opencfd": [
            "applications/utilities/preProcessing/setFields",
            ["src/meshTools/topoSet", "src/meshTools/sets"],
            {"path": "src/meshTools/searchableSurfaces", "shared": True},
            *_OPENCFD_SIDE_SOURCES,
        ],
    },
    "system/createPatchDict": {
        # The application, then the polyPatch classes `patchInfo` constructs:
        # the basic and constraint ones in OpenFOAM/meshes, mapped patches,
        # and cyclicAMI -- which Foundation removed with its whole subtree at
        # v11, taking its keys (AMIMethod, lowWeightCorrection, …) along. That
        # is a reader ending while the file lives on, so it is bounded.
        # `constructFrom set` reads a set *file* by name, not a source, so the
        # topoSet sources are deliberately absent: their hits here are words
        # like `patches` matched in unrelated code. Foundation 13 added
        # `constructFrom zone`, whose zone is a zoneGenerator, hence its
        # geometry keys (box, centre, radius, …) from there on.
        #
        # Of OpenFOAM/meshes, only what reads the patchInfo dictionary
        # createPatch hands to polyPatch::New -- the patch classes and
        # patchIdentifier (inGroups) -- and, from v13, the zone generator
        # selection (zoneGeneration: `type`) and boundBox (a box generator's
        # min/max). The rest of meshes reads other files under the same words:
        # `owner`/`neighbour` are polyMesh's mesh files, `point1`/`point2`
        # plane.C's three-point form. Whole, it had to be `shared`; narrowed,
        # every literal it holds is this dictionary's own key.
        "foundation": [
            "applications/utilities/mesh/manipulation/createPatch",
            *_PATCH_INFO_READERS,
            {"path": "src/OpenFOAM/meshes/boundBox", "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/zoneGeneration",
             "first": "foundation-13"},
            # The patch face generator reads patch/patches through
            # polyBoundaryMesh::patchSet(dict).
            {"path": "src/OpenFOAM/meshes/polyMesh/polyBoundaryMesh",
             "first": "foundation-13"},
            "src/meshTools/mappedPatches",
            {"path": "src/meshTools/AMIInterpolation", "last": "foundation-10"},
            # regionCoupled/regionCoupledWall: polyPatch types in meshTools
            # (regionCoupledPolyPatch.C:38) reading neighbourRegion,
            # neighbourPatch, flipNormals and surface (regionCoupledBase.C
            # :149-156), until Foundation 10 removed the subtree.
            {"path": "src/meshTools/regionCoupled", "last": "foundation-9"},
            {"path": "src/meshTools/zoneGenerators", "first": "foundation-13"},
        ],
        # OpenCFD's createPatch also builds each new patch's fields from a
        # `patchFields` dictionary from v2206 (createPatch.C has no
        # `patchFields` before it), read by fvPatchFieldBase -- `patchType`,
        # `value`. Only that class's directory, and bounded: the whole of
        # fvPatchFields would make axis/centre/point1 read as OpenCFD keys of
        # this file through unrelated boundary conditions.
        "opencfd": [
            "applications/utilities/mesh/manipulation/createPatch",
            *_PATCH_INFO_READERS,
            "src/meshTools/mappedPatches",
            "src/meshTools/AMIInterpolation",
            {"path": "src/finiteVolume/fields/fvPatchFields/fvPatchField",
             "first": "opencfd-v2206"},
        ],
    },
    "system/createBafflesDict": {
        # As createPatchDict, plus the surface the `searchableSurface`
        # selection builds and the patchFields block. The face selections are
        # the application's own (faceSelection), not topoSet sources. OpenCFD
        # iterates `patches { master {…} slave {…} }` without naming either
        # side, so those two have no literal there whatever the map says --
        # Foundation 10 on spells them out. faceZoneToCell's `master` is a
        # face-action word and the radius1 trap if its subtree were mapped.
        #
        # Every library here is handed a dictionary of this file and reads its
        # keys on the file's behalf, so none is shared: the patch classes the
        # patchInfo dictionary (as createPatchDict), searchableSurfaces the
        # `searchableSurface` selection's surface (searchableSurfaceSelection.C
        # calls searchableSurface::New on it), and fvPatchField -- the base
        # class only, as createPatchDict's OpenCFD entry -- the patchFields
        # block's patchType/value. Foundation's searchableBox reads min/max
        # through boundBox's dictionary constructor from v12, the release that
        # gave boundBox one -- a plain path, since before it the directory
        # quotes neither word. The rest of fvPatchFields is the boundary
        # conditions, whose `origin` (fixedProfile) is another key.
        "foundation": [
            "applications/utilities/mesh/manipulation/createBaffles",
            *_PATCH_INFO_READERS,
            "src/OpenFOAM/meshes/boundBox",
            "src/meshTools/mappedPatches",
            "src/meshTools/searchableSurfaces",
            "src/finiteVolume/fields/fvPatchFields/fvPatchField",
            {"path": "src/meshTools/AMIInterpolation", "last": "foundation-10"},
            # As createPatchDict: the regionCoupled patch types, F7-F9.
            {"path": "src/meshTools/regionCoupled", "last": "foundation-9"},
        ],
        "opencfd": [
            "applications/utilities/mesh/manipulation/createBaffles",
            *_PATCH_INFO_READERS,
            "src/meshTools/mappedPatches",
            "src/meshTools/searchableSurfaces",
            "src/finiteVolume/fields/fvPatchFields/fvPatchField",
            "src/meshTools/AMIInterpolation",
        ],
    },
    "system/fvConstraints": {
        # Foundation only, from v9 (read_by below). The constraints in
        # src/fvConstraints, the file itself in cfdTools; the cell selection
        # moved three times -- fvCellSet in finiteVolume (v9-v12) delegating
        # to meshTools' polyCellSet from v11, then fvCellZone over
        # zoneGenerators from v13. fvCellSet/fvCellZone is one class renamed;
        # polyCellSet and zoneGenerators each start and end inside the span.
        # Of cfdTools, only general/fvConstraints, which reads this file
        # (`type`, `libs` of each constraint); the rest is other dictionaries
        # under the same words -- MRFZone's `axis`, the porosity models' `rho`.
        "foundation": [
            "src/fvConstraints",
            "src/finiteVolume/cfdTools/general/fvConstraints",
            ["src/finiteVolume/fvMesh/fvCellSet",
             "src/finiteVolume/fvMesh/fvCellZone"],
            {"path": "src/meshTools/sets/polyCellSet",
             "first": "foundation-11", "last": "foundation-12"},
            {"path": "src/meshTools/zoneGenerators", "first": "foundation-13"},
            # As in setFieldsDict: the selector and boundBox from 13, and the
            # patch reader from 14, whose patchCells/nearPatchCells are the
            # first cell generators to read patch/patches.
            {"path": "src/OpenFOAM/meshes/zoneGeneration",
             "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/boundBox", "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/polyMesh/polyBoundaryMesh",
             "first": "foundation-14"},
            # fixedTemperature/fixedValue/zeroDimensionalFixedPressure hand
            # their value's dictionary to Function1::New, so the Function1
            # reads this file's keys: a plain reader, narrowed to the table,
            # the one form the schema describes (`values`; EmbeddedTableReader
            # F9 :42, TableReader.H's default keyword at F14). The rest of
            # Function1 would make `duration` (squarePulse, ramps) read where
            # the constraint-level key is ineffective.
            "src/OpenFOAM/primitives/functions/Function1/Table",
        ],
    },
    "system/meshQualityDict": {
        # Read by whatever includes it -- snappyHexMeshDict's
        # meshQualityControls, foamyHexMesh -- so the readers are those of
        # snappy's mesh-quality block, with the same Foundation rename.
        # Of snappyHexMesh, the three directories that read the block
        # (motionDict/paramDict): meshRefinementProblemCells (minArea,
        # maxNonOrtho, minVolCollapseRatio, …), snappyLayerDriver (relaxed),
        # and -- Foundation 12 on, where motionSmoother moved into
        # snappyHexMesh -- motionSmootherAlgo (errorReduction, nSmoothScale).
        # Every quote of one of this file's keys there reads that dictionary,
        # so they are plain readers, not shared.
        "foundation": [
            ["src/dynamicMesh/motionSmoother", "src/meshCheck"],
            "src/mesh/snappyHexMesh/meshRefinement",
            "src/mesh/snappyHexMesh/snappyHexMeshDriver",
            {"path": "src/mesh/snappyHexMesh/motionSmoother",
             "first": "foundation-12"},
        ],
        "opencfd": [
            "src/dynamicMesh/motionSmoother",
            "src/mesh/snappyHexMesh/meshRefinement",
            "src/mesh/snappyHexMesh/snappyHexMeshDriver",
        ],
    },
    "system/surfaceFeatureExtractDict": {
        # The application reads everything; OpenCFD split the extraction
        # methods into a subdirectory of it. Foundation replaced the utility
        # with surfaceFeatures at v8 (read_by below).
        "*": ["applications/utilities/surface/surfaceFeatureExtract"],
    },
    "system/surfaceFeaturesDict": {
        # Foundation's replacement for surfaceFeatureExtract; OpenCFD never
        # had it (read_by below). `subsetFeatures { plane { … } }` is read
        # by the plane class from v9, when surfaceFeatures.C changed
        # `plane(subsetDict.lookup("plane")())` -- an Istream, no keys -- to
        # `plane(subsetDict.subDict("plane"))`. The class reads planeType in
        # every release, so unbounded it would report v7-v8 as reading keys
        # this file could not reach there.
        "foundation": [
            "applications/utilities/surface/surfaceFeatures",
            {"path": "src/OpenFOAM/meshes/primitiveShapes/plane",
             "first": "foundation-9"},
        ],
    },
    "system/refineMeshDict": {
        # The application and the cutting-direction code it drives, which
        # Foundation moved to src/polyTopoChange at v12. directions.C reads
        # the vectors (e1/e2, tan1/tan2) itself; only OpenCFD's `user`
        # system (v2506 on) hands userCoeffs to coordinateSystem::New, so the
        # coordinate classes read for refineMeshDict there and nowhere else --
        # no Foundation release's refineMesh uses them. The `zones`
        # selection (Foundation 13 on) goes through zoneGenerators; before it
        # the cells came from a cellSet file read by name. As in
        # setFieldsDict, the selector (zoneGeneration: `type`) and boundBox
        # (a box generator's min/max) sit outside the generators; patchCells
        # and nearPatchCells, the cell generators that read patch/patches
        # through polyBoundaryMesh::patchSet(dict), arrive in 14.
        "foundation": [
            "applications/utilities/mesh/manipulation/refineMesh",
            ["src/dynamicMesh/meshCut", "src/polyTopoChange/meshCut"],
            {"path": "src/meshTools/zoneGenerators", "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/zoneGeneration",
             "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/boundBox", "first": "foundation-13"},
            {"path": "src/OpenFOAM/meshes/polyMesh/polyBoundaryMesh",
             "first": "foundation-14"},
        ],
        "opencfd": [
            "applications/utilities/mesh/manipulation/refineMesh",
            "src/dynamicMesh/meshCut",
            # Shared: the same classes read every other coordinate system.
            {"path": "src/OpenFOAM/primitives/coordinate",
             "first": "opencfd-v2506", "shared": True},
        ],
    },
    "constant/regionProperties": {
        # regionProperties.C to Foundation 10; from 11 foamMultiRun's
        # regionSolvers reads it, and only when controlDict has no
        # regionSolvers of its own.
        "foundation": [
            ["src/regionModels/regionModel/regionProperties",
             "applications/solvers/foamMultiRun/regionSolvers"],
        ],
        "opencfd": ["src/meshTools/regionModel/regionProperties"],
    },
    "system/extrudeMeshDict": {
        # The application and the extrude models. Foundation moved the
        # application up a level at v11. The coordinate classes are NOT here:
        # their only contribution would be `type` (Foundation 13's
        # `extrudeModel { type …; }`) matched in EulerCoordinateRotation on
        # OpenCFD, which reads no such key -- the radius1 shape again.
        "foundation": [
            "src/mesh/extrudeModel",
            ["applications/utilities/mesh/generation/extrude/extrudeMesh",
             "applications/utilities/mesh/generation/extrudeMesh"],
        ],
        "opencfd": [
            "src/mesh/extrudeModel",
            "applications/utilities/mesh/generation/extrude/extrudeMesh",
        ],
    },
}

#: Keys a dictionary's readers build at run time, scoped to that dictionary:
#: the top-level `runtime_assembled` list's meaning, for words that are plain
#: keys in other files and must not be suppressed there.
#:
#: decomposeParDict: Foundation 14 reads each method's settings from a
#: dictionary named after the method, `distributionDict.typeOrEmptyDict(
#: methodType)` in decompositionMethod.C (`subOrEmptyDict(methodType +
#: "Coeffs")` in 13). The only literal of `simple`, `scotch`, … is the
#: method's TypeName, which every release of both forks has, so a scan would
#: read the key as present everywhere. The `<method>Coeffs` spelling is
#: already caught by the global `<Model>Coeffs` rule.
RUNTIME_ASSEMBLED_IN: dict[str, tuple[str, ...]] = {
    "system/decomposeParDict": (
        "hierarchical", "manual", "metis", "multiLevel", "scotch", "simple",
        "structured", "zoltan",
    ),
}

#: Which releases read the dictionary at all, per fork, where that is not
#: every release. ``None`` is a fork that reads it in no release. ``first`` and
#: ``last`` are inclusive release names as foamlore spells its checkouts;
#: ``witness`` is the path whose presence in exactly the bounded releases
#: confirms the bounds. Outside them every key is "file not read" -- a fact
#: about the file, not an absence of the key -- and literals found elsewhere
#: in the tree are not evidence. This is foamlore's RENAMED_PAIR generalised;
#: the turbulence pair is declared here so that hard-coded set can go.
#:
#: Only half of the pair is bounded. Foundation renamed turbulenceProperties
#: to momentumTransport at v8 but never stopped reading the old name:
#: `momentumTransportModel::readModelDict` falls back to
#: `constant/turbulenceProperties` whenever `momentumTransport` has no header,
#: in every release v8-v14. So Foundation reads turbulenceProperties in all
#: eight, and a `last: foundation-7` bound would be refuted by that very
#: literal in momentumTransportModel.C.
READ_BY: dict[str, dict[str, dict[str, str] | None]] = {
    "constant/momentumTransport": {
        "foundation": {"first": "foundation-8",
                       "witness": "src/MomentumTransportModels"},
        "opencfd": None,
    },
    "system/fvConstraints": {
        "foundation": {"first": "foundation-9", "witness": "src/fvConstraints"},
        "opencfd": None,
    },
    "system/surfaceFeatureExtractDict": {
        "foundation": {
            "last": "foundation-7",
            "witness": "applications/utilities/surface/surfaceFeatureExtract",
        },
    },
    "system/surfaceFeaturesDict": {
        "opencfd": None,
    },
}

#: Keys known to be assembled at run time, so a literal scan cannot see them
#: whatever subtree it is pointed at. Passed through so the oracle reports
#: `no-verdict` rather than `UNSEEN`, which would read as "the fork dropped it".
#:
#: **This list, and `known_unseen` below, mean the scan should not LOOK -- not
#: that the key is unsupported.** The distinction is not academic: both lists
#: suppress a verdict, and a key suppressed in every release leaves a span with
#: no evidence at all, which published bare asserts "supported in no release"
#: about a key nobody measured. Five keys were doing exactly that before
#: foamlore added its `no_evidence` refusal -- three of them from this list.
#: A suppression written for one consumer became an assertion to another, and
#: nothing here said which it was.
#: `executeInterval` is `prefix_ + "Interval"` and was one reading away from
#: being retagged out of Foundation during item 9; `executeControl` is the same
#: construction, found by the index this map was built from. Note `writeControl`
#: and `writeInterval` are *not* here: the function objects assemble them the
#: same way, but `Time` also reads them as plain literals, so a scan does see
#: them. `<Model>Coeffs` is `typeName + "Coeffs"` — 41 of
#: `turbulenceProperties`'s 63 `BOTH` keys, all generic placeholders whose real
#: facts foamlore already owns.
RUNTIME_ASSEMBLED = (
    "executeInterval",
    "executeControl",
    # `coeffs_(dict.optionalSubDict(type() + "Coeffs"))` in
    # advectionDiffusionPatchDistMethod, both forks. Named explicitly rather
    # than caught by the rule below because it is not a `<Model>Coeffs` model
    # dictionary, and because a literal *does* exist for it in OpenCFD -- in
    # src/optimisation/adjointOptimisation, an unrelated subtree reading its
    # own dictionary. The radius1 pattern: a name matched, the wrong reader
    # owned it.
    "advectionDiffusionCoeffs",
    # `word refCellName = field.name() + "RefCell"` in findRefCell.C, and
    # likewise RefPoint and RefValue, so the key is the field's own name plus a
    # suffix and no literal exists for any of the three. Solvers call
    # `setRefCell(p, simple.dict(), pRefCell, pRefValue)` where those are C++
    # variables, not strings. Shipped fvSolution dictionaries do set them.
    #
    # pRefCell was in `known_unseen` until 2026-09-08, which was the wrong
    # list: it said "read by neither fork" when the truth is "assembled, so
    # unseeable". pRefPoint and pRefValue were in no list at all and came back
    # as spans with no evidence.
    "pRefCell",
    "pRefPoint",
    "pRefValue",
)


def _model_coeff_keys(names: set[str]) -> list[str]:
    """The `<Model>Coeffs` names, which OpenFOAM builds as `typeName + "Coeffs"`.

    These cannot be seen by any literal scan, whatever subtree it is pointed
    at, so they must reach the oracle as `no-verdict` rather than `UNSEEN` --
    an absence would read as the fork having dropped the model.

    Derived from the key table rather than listed, because the set grows every
    time foamlore measures a family, and an out-of-date list would silently
    start reporting new models as absent.

    **Not a suffix rule**, and `printCoeffs` is why. It ends in `Coeffs` and is
    not a model dictionary at all -- it is a structural boolean that OpenFOAM
    reads as a plain literal, so suppressing it would throw away a verdict that
    is genuinely available. Structural keys are excluded here for that reason;
    they are measured like any other key and tagged separately.
    """
    return sorted(n for n in names
                  if n.endswith("Coeffs") and n not in STRUCTURAL_KEYS
                  and n not in LITERAL_COEFFS)

#: Keys `schemas/turbulence_structure.py` hand-owns: the dictionary's skeleton
#: and its selectors, not a model coefficient. Flagged rather than dropped,
#: which is a deliberate reading of where item 5's boundary actually runs.
#:
#: Item 5 forbids foamlore *emitting a `KeySchema`* for these, and the reason is
#: mechanical: `schemas/builtin.py` loads the generated modules after
#: `turbulence_structure`, so an emitted entry would silently override the
#: hand-written one rather than collide with it. The oracle emits **data** — a
#: measured span per fork, which FoDE consumes into its own module — so that
#: override cannot happen and the mechanism does not transfer.
#:
#: Dropping them instead would leave 22 hand-asserted `BOTH` claims (eleven
#: keys across two dictionaries) permanently unaudited, which is the thing item
#: 11 exists to end. They are measurable: every one resolves inside the scoped
#: reader path, `simulationType` in two files and `printCoeffs` in eight. So the
#: fact goes to foamlore and everything else about the key stays here, which is
#: the by-kind-of-claim line item 11 settled on. The flag marks that split
#: explicitly so a reader of this file is not left to infer it.
#: `…Coeffs` names that are not `typeName + "Coeffs"` but plain literals,
#: so the rule above must not suppress them: refineMeshDict's coordinate
#: system sub-dictionaries, which refineMesh's directions.C quotes
#: (`dict.subDict("globalCoeffs")`, F7 :318; optionalSubDict from F13;
#: v2606 :316/:347/:371). Foundation 14 is the exception: it reads the bare
#: `global`/`patchLocal` through optionalTypeDict, which falls back to
#: `typeName + "Coeffs"` (dictionary.C:929) -- so at 14 these two are read
#: but quoted nowhere, and an unseen verdict there is that fallback.
#: Likewise surfaceFeatureExtractDict's method sub-dictionaries: Foundation 7
#: `subDict("extractFromFileCoeffs")` (surfaceFeatureExtract.C:153/:190),
#: OpenCFD `optionalSubDict(…)` (extractFromFile.C:59, extractFromSurface.C:58).
LITERAL_COEFFS = frozenset({
    "globalCoeffs", "patchLocalCoeffs", "userCoeffs",
    "extractFromFileCoeffs", "extractFromSurfaceCoeffs",
})

STRUCTURAL_KEYS = (
    "simulationType",
    "RAS",
    "LES",
    "laminar",
    "RASModel",
    "LESModel",
    "laminarModel",
    "model",
    "turbulence",
    "printCoeffs",
    "delta",
)

#: Keys a literal scan finds nowhere in *either* fork, for reasons already
#: established, so an `UNSEEN` verdict on them is expected rather than a
#: finding. Recorded here so the oracle does not re-report them every run.
#:
#: Only keys unseen in both forks belong here. A key unseen in one fork is
#: exactly what this exercise is looking for, so listing it would suppress the
#: finding — `pRefPoint` (unseen in OpenCFD, read by Foundation) and
#: `advectionDiffusionCoeffs` (unseen in Foundation) are deliberately left out
#: as live candidates.
#:
#: `minFlatness` is an upstream defect: documented in the shipped
#: `meshQualityDict` and read by neither fork, reported to OpenCFD as #3592.
#: `minFlatness` is the only entry, and the only genuine both-fork absence
#: this exercise found: every other symmetric absence turned out to be a
#: missing reader path. `pRefCell` was here until 2026-09-08 and belongs in
#: `RUNTIME_ASSEMBLED` -- it is unseeable, not unread.
KNOWN_UNSEEN = (
    "minFlatness",
)


def claimed_keys(module_name: str) -> list[dict[str, object]]:
    """Every bare key name in `module_name`, with the tags FoDE claims for it.

    v3 sends every claim, not only `BOTH`: the dictionaries added since v1.15
    carry mostly narrower spans (`Foundation v7-v13`, `OpenCFD v2206-v2606`),
    and a BOTH-only list sent topoSetDict, setFieldsDict, fvConstraints and
    both surface-feature files with no keys at all. `claimed` is the list of
    tag strings verbatim from `schemas/_base.py`. A name used in several
    places of one file is one row, its claims the union -- a literal scan
    cannot tell the places apart. A status-only row (`renamed`,
    `ineffective`) has no tag and is sent with `claimed: []`: a deprecated
    spelling's span is still worth measuring, and an empty claim cannot be
    contradicted.

    Wildcard rows (`<parent>.*`) and names that are not identifiers (the
    `*` of a user-named top level) are dropped: they carry no name the source
    could contain. The bare name is what a C++ literal would be, so the
    `<parent>.` prefix goes too.
    """
    mod = importlib.import_module(module_name)
    claims: dict[str, set[str]] = {}
    for table_key, schema in mod.SCHEMAS.items():
        if table_key.endswith(".*"):
            continue
        name = getattr(schema, "key", None) or table_key.rsplit(".", 1)[-1]
        if not name.replace("_", "").isalnum() or not name[0].isalpha():
            continue
        claims.setdefault(name, set()).update(schema.supported_in or ())
    order = {FOUNDATION_SERIES: "0", OPENCFD_SERIES: "1"}
    return [{"key": name,
             "claimed": sorted(tags, key=lambda t: order.get(t, t))}
            for name, tags in sorted(claims.items())]


def build() -> dict:
    dictionaries: list[dict[str, object]] = []
    # Collected as the rows are built rather than re-walked out of `dictionaries`
    # afterwards: that dict's values are heterogeneous, so reading a key back out of it
    # gives the join of every value type rather than the row list that went in.
    all_keys: set[str] = set()
    for path, module_name in MODULES.items():
        readers = READERS.get(path)
        if not readers:
            raise SystemExit(f"no READERS entry for {path}")
        keys = claimed_keys(module_name)
        all_keys.update(str(entry["key"]) for entry in keys)
        row: dict[str, object] = {
            "file": path,
            "module": module_name.replace(".", "/") + ".py",
            "readers": readers,
        }
        if path in READ_BY:
            row["read_by"] = READ_BY[path]
        if path in RUNTIME_ASSEMBLED_IN:
            row["runtime_assembled"] = sorted(RUNTIME_ASSEMBLED_IN[path])
        row["keys"] = keys
        dictionaries.append(row)
    return {
        "schema": SCHEMA,
        "note": (
            "Generated by tools/gen_reader_paths.py from schemas/ — do not "
            "hand-edit; edit READERS in that script and re-run. `readers` is "
            "hand-authored, `keys` is derived from the live registry."
        ),
        # Load-bearing, not advisory. A verdict set built from two pinned
        # releases is a cross-check artifact: a disagreement between two
        # implementations means a measurement error rather than a release
        # difference, which is what makes the comparison worth running. It is
        # NOT a source of supported_in. `functions.mode` is the demonstration:
        # on foundation-12 against opencfd-v2606 it reads as OpenCFD-only,
        # and Foundation ships fieldMinMax reading it at v7 and v8 before
        # dropping the model at v9. Publishing that pair's verdict would
        # replace one wrong tag with another and give it the authority of a
        # measurement. Cross-check on two, publish from nineteen.
        "verdicts_publishable_from": "all_releases",
        "exclude_dirs": ["lnInclude"],
        "runtime_assembled": sorted(
            set(RUNTIME_ASSEMBLED)
            | set(_model_coeff_keys(all_keys))),
        "known_unseen": list(KNOWN_UNSEEN),
        "structural_keys": list(STRUCTURAL_KEYS),
        "dictionaries": dictionaries,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if the committed file is stale")
    args = ap.parse_args()

    payload = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not OUT.is_file():
            print(f"{OUT.name} is missing; run tools/gen_reader_paths.py")
            return 1
        if OUT.read_text(encoding="utf-8") != payload:
            print(f"{OUT.name} is stale; re-run tools/gen_reader_paths.py")
            return 1
        print(f"{OUT.name} is current")
        return 0

    OUT.write_text(payload, encoding="utf-8")
    n = sum(len(d["keys"]) for d in build()["dictionaries"])
    print(f"wrote {OUT.relative_to(REPO_ROOT)}: "
          f"{len(MODULES)} dictionaries, {n} keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
