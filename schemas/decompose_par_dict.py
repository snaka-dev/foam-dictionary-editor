# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/decomposeParDict`.

Read from `src/parallel/decompose/` of every measured release (Foundation 7-14
and dev, OpenCFD v2106-v2606), plus `argList.C` for `distributed`/`roots`. The
forks agree on the core and differ at the edges:

- **Choosing the method.** OpenCFD and Foundation 7-9 read `method`. Foundation
  10 split it into `decomposer` (decomposePar) and `distributor` (run-time load
  balancing), each read with `method` as its backwards-compatible fallback
  (`lookupBackwardsCompatible({"decomposer", "method"})`), so `method` still
  works there.
- **Where the coefficients live.** Both look for `<method>Coeffs` first.
  OpenCFD then tries a generic `coeffs` dictionary (`cfindCoeffsDict`) and
  then the top level of the file; Foundation 7-12 the top level
  (`optionalSubDict`), so `n` may sit beside `method` there. Foundation 13
  reads `<method>Coeffs` only (`subOrEmptyDict`), and Foundation 14 a block
  named after the method itself, `hierarchical { n …; }`, before
  `<method>Coeffs` (`typeOrEmptyDict`).
- **The method list.** `kahip` is OpenCFD's; `zoltan` (v10), `random` (v11 in
  Foundation) and `parMetis` (v12) arrived later, and `zoltan`/`parMetis`/
  `ptscotch` are distributors only in Foundation 10+.

Left out on purpose: the pre-2014 top-level constraint spellings
(`preservePatches (…);` beside `method`). OpenCFD still reads them with an age
warning and Foundation dropped them at v10, no tutorial uses them, and a plain
`preservePatches` entry would also answer for a constraint *named*
`preservePatches` inside `constraints { }`, which the tutorials do use. Also
left out: kahip's and Zoltan's tuning parameters (Zoltan's are passed through
to the library verbatim) and OpenCFD's `geometric` constraint internals.
"""
from __future__ import annotations

from dataclasses import replace

from schemas._base import (
    BOTH,
    FOUNDATION_SERIES,
    FOUNDATION_V7_V12,
    FOUNDATION_V10_V14,
    FOUNDATION_V11_V14,
    FOUNDATION_V12_V14,
    FOUNDATION_V14,
    OPENCFD_SERIES,
    ChoiceItem,
    KeySchema,
    entry,
)

TARGET_FILE = "decomposeParDict"

# A region's or a level's own settings repeat the top-level keys (`method`,
# `numberOfSubdomains`, `coeffs`), so these two keep the flat fallback even
# though the wildcards below make them namespaces.
OPEN_NAMESPACES = ("regions", "multiLevelCoeffs")

_OPENCFD = (OPENCFD_SERIES,)
_FOUNDATION_10 = (FOUNDATION_V10_V14,)

_METHOD_CHOICES = (
    ChoiceItem(
        "scotch",
        "Graph partitioning that balances cell counts and keeps the processor "
        "boundaries small. Needs no coefficients: the usual choice.",
        BOTH,
    ),
    ChoiceItem(
        "simple",
        "Splits the domain into n.x × n.y × n.z boxes along the axes, one after "
        "the other. Needs n (and optionally delta).",
        BOTH,
    ),
    ChoiceItem(
        "hierarchical",
        "Like simple, but the splitting order is chosen with 'order' (e.g. xyz). "
        "Needs n and order.",
        BOTH,
    ),
    ChoiceItem(
        "metis",
        "Graph partitioning with the METIS library, an alternative to scotch. "
        "Only works if OpenFOAM was built with METIS.",
        BOTH,
    ),
    ChoiceItem(
        "manual",
        "Reads the processor of every cell from a file named by dataFile.",
        BOTH,
    ),
    ChoiceItem(
        "multiLevel",
        "Decomposes in stages, e.g. first across nodes, then across the cores of "
        "each node; the levels go in multiLevelCoeffs.",
        BOTH,
    ),
    ChoiceItem(
        "structured",
        "Decomposes selected patches with another method and extends that "
        "decomposition into the mesh; for layered or extruded meshes.",
        BOTH,
    ),
    ChoiceItem(
        "ptscotch",
        "Parallel scotch, for redistributing a mesh that is already decomposed. "
        "Not for decomposePar itself.",
        BOTH,
        note="In Foundation v10 and later it is a distributor only.",
    ),
    ChoiceItem(
        "none",
        "No decomposition: every cell stays on processor 0.",
        BOTH,
    ),
    ChoiceItem(
        "random",
        "Assigns each cell to a random processor. For testing only.",
        (FOUNDATION_V11_V14, OPENCFD_SERIES),
    ),
    ChoiceItem(
        "kahip",
        "Graph partitioning with the KaHIP library, an alternative to scotch.",
        _OPENCFD,
    ),
    ChoiceItem(
        "zoltan",
        "Load balancing with the Zoltan library while the case runs in parallel.",
        _FOUNDATION_10,
        note="A distributor only; parameters go in zoltanCoeffs.",
    ),
    ChoiceItem(
        "parMetis",
        "Load balancing with the ParMETIS library while the case runs in parallel.",
        (FOUNDATION_V12_V14,),
        note="A distributor only.",
    ),
)

_CONSTRAINT_TYPES = (
    ChoiceItem(
        "preserveFaceZones",
        "Keeps both sides of each face of the listed faceZones on one processor.",
        BOTH,
    ),
    ChoiceItem(
        "preservePatches",
        "Keeps the cells on both sides of the listed patches (e.g. a cyclic pair) "
        "on one processor.",
        BOTH,
    ),
    ChoiceItem(
        "preserveBaffles",
        "Keeps both sides of every baffle on one processor.",
        BOTH,
    ),
    ChoiceItem(
        "singleProcessorFaceSets",
        "Puts all faces of each listed faceSet on a single processor.",
        BOTH,
    ),
    ChoiceItem(
        "refinementHistory",
        "Keeps cells that came from one refined parent together, so dynamic "
        "refinement can undo the refinement in parallel.",
        BOTH,
    ),
    ChoiceItem(
        "geometric",
        "Keeps the cells inside given geometric regions on one processor.",
        _OPENCFD,
    ),
)

_N = (
    "Number of pieces along x, y and z, e.g. (2 2 1). Their product must equal "
    "numberOfSubdomains."
)
_DELTA = (
    "Small rotation of the axes before cutting, so that cells lying exactly on "
    "a cut plane are not split arbitrarily. Rarely changed."
)
_DELTA_NOTE = "Required in Foundation v7-v8; optional, defaulting to 0.001, since."
_ORDER = (
    "The order in which the directions are cut: one of xyz, xzy, yxz, yzx, zxy, "
    "zyx."
)
_ORDER_NOTE = "Required in Foundation; optional in OpenCFD, where it defaults to xyz."
_DATA_FILE = (
    "File holding the processor number of every cell, in the order of the "
    "cells, as written by e.g. decomposePar -cellDist."
)
_PROCESSOR_WEIGHTS = (
    "Relative share of the cells for each processor, one number per processor, "
    "for machines whose cores differ in speed. Omit for an even split."
)

_LB_METHOD = (
    "Zoltan's load-balancing algorithm, passed to the library as written: "
    "graph, hypergraph, rcb, rib, hsfc, …"
)

_ORDER_CHOICES = tuple(
    ChoiceItem(o, f"Cut along {o[0]}, then {o[1]}, then {o[2]}.", BOTH)
    for o in ("xyz", "xzy", "yxz", "yzx", "zxy", "zyx")
)


def _coeffs_block(name: str, method: str, supported: tuple[str, ...] = BOTH) -> KeySchema:
    return entry(
        name, f"{method} coefficients",
        f"Coefficients of the {method} method. Read only when method is "
        f"{method}; the other *Coeffs blocks in the file are ignored.",
        supported_in=supported,
    )


def _geometric(
    parent: str, supported: tuple[str, ...], order: bool = True,
) -> dict[str, KeySchema]:
    """`n`, `delta` and (for hierarchical) `order` as they read inside *parent*.

    *parent* "" gives the top-level spelling.
    """
    prefix = f"{parent}." if parent else ""
    keys = {
        f"{prefix}n": KeySchema(
            key="n", label="Pieces per direction", description=_N,
            supported_in=supported, required=True,
        ),
        f"{prefix}delta": KeySchema(
            key="delta", label="Delta", description=_DELTA,
            supported_in=supported, default="0.001", note=_DELTA_NOTE,
        ),
    }
    if order:
        keys[f"{prefix}order"] = KeySchema(
            key="order", label="Order", description=_ORDER,
            supported_in=supported, choices=_ORDER_CHOICES, note=_ORDER_NOTE,
        )
    return keys


def _method_block(method: str) -> KeySchema:
    return entry(
        method, f"{method} coefficients",
        f"Coefficients of the {method} method, in Foundation v14's spelling: a "
        f"block named after the method. {method}Coeffs is still read when this "
        f"block is absent.",
        supported_in=(FOUNDATION_V14,),
    )


_TOP_LEVEL_NOTE = (
    "Written at the top level, beside method. Foundation v13 and later read it "
    "only inside the method's own block."
)


SCHEMAS: dict[str, KeySchema] = {
    # ── the decomposition itself ─────────────────────────────────────────────
    "numberOfSubdomains": KeySchema(
        key="numberOfSubdomains", label="Number of subdomains",
        description="How many pieces to cut the mesh into, normally the number of "
                    "processor cores the case will run on (mpirun -np). "
                    "decomposePar writes one processor* directory per piece.",
        supported_in=BOTH,
        required=True,
    ),
    "method": entry(
        "method", "Method",
        "How the cells are shared out among the subdomains. scotch is the usual "
        "choice and needs no coefficients; simple and hierarchical cut the domain "
        "into boxes and need n.",
        choices=_METHOD_CHOICES,
        note="Foundation v10 and later read decomposer first and fall back to "
             "method, so method still works there.",
    ),
    "decomposer": entry(
        "decomposer", "Decomposer",
        "The method decomposePar uses to cut the mesh into subdomains. The same "
        "choices as method, which it replaces in Foundation v10 and later.",
        choices=_METHOD_CHOICES,
        supported_in=_FOUNDATION_10,
    ),
    "distributor": entry(
        "distributor", "Distributor",
        "The method used to redistribute the cells while the case runs in "
        "parallel (load balancing, e.g. with dynamic refinement). Not used by "
        "decomposePar.",
        choices=_METHOD_CHOICES,
        supported_in=_FOUNDATION_10,
    ),
    "libs": entry(
        "libs", "Libraries",
        "Extra libraries to load for a decomposer or distributor that is not "
        "built in, e.g. (\"libzoltanDecomp.so\").",
        supported_in=_FOUNDATION_10,
    ),

    # ── coefficients ─────────────────────────────────────────────────────────
    "coeffs": entry(
        "coeffs", "Coefficients",
        "Coefficients of the chosen method, whatever it is. Used when there is "
        "no <method>Coeffs block for it.",
        supported_in=_OPENCFD,
        note="Foundation has no generic coeffs block: it reads <method>Coeffs, "
             "or else the keys at the top level of the file.",
    ),
    "simpleCoeffs": _coeffs_block("simpleCoeffs", "simple"),
    "hierarchicalCoeffs": _coeffs_block("hierarchicalCoeffs", "hierarchical"),
    "manualCoeffs": _coeffs_block("manualCoeffs", "manual"),
    "metisCoeffs": _coeffs_block("metisCoeffs", "metis"),
    # ptscotch.C quotes "scotchCoeffs" too (Foundation 7-12, OpenCFD
    # findCoeffsDict("scotchCoeffs")); Foundation 13 builds every method's
    # name generically (methodType + "Coeffs"), so ptscotch there reads its own.
    "scotchCoeffs": replace(
        _coeffs_block("scotchCoeffs", "scotch"),
        note="ptscotch reads it too in OpenCFD and Foundation 7-12; from "
             "Foundation 13 ptscotch reads ptscotchCoeffs (14: also "
             "ptscotch).",
    ),
    "kahipCoeffs": _coeffs_block("kahipCoeffs", "kahip", _OPENCFD),
    "zoltanCoeffs": entry(
        "zoltanCoeffs", "zoltan coefficients",
        "Parameters handed to the Zoltan library as they are written, e.g. "
        "lb_method (graph, hypergraph, rcb, …).",
        supported_in=_FOUNDATION_10,
    ),
    "multiLevelCoeffs": entry(
        "multiLevelCoeffs", "multiLevel coefficients",
        "One sub-dictionary per level, each with its own numberOfSubdomains and "
        "method. The product of the levels' numberOfSubdomains must equal the "
        "total.",
    ),
    "structuredCoeffs": entry(
        "structuredCoeffs", "structured coefficients",
        "patches to decompose, and the method (with its coefficients) used to "
        "decompose them.",
    ),
    "structuredCoeffs.patches": entry(
        "patches", "Patches",
        "The patches whose faces are decomposed; the decomposition is then "
        "carried into the mesh from them.",
    ),
    "structuredCoeffs.method": entry(
        "method", "Method",
        "The method used to decompose the patches.",
        choices=_METHOD_CHOICES,
    ),
    **_geometric("coeffs", _OPENCFD),
    **_geometric("simpleCoeffs", BOTH, order=False),
    **_geometric("hierarchicalCoeffs", BOTH),
    **_geometric("simple", (FOUNDATION_V14,), order=False),
    **_geometric("hierarchical", (FOUNDATION_V14,)),
    # OpenCFD and Foundation 7-12 also take them at the top level.
    **{
        k: replace(v, note=" ".join(filter(None, (v.note, _TOP_LEVEL_NOTE))))
        for k, v in _geometric("", (FOUNDATION_V7_V12, OPENCFD_SERIES)).items()
    },
    # Foundation v14: a block named after the method.
    **{m: _method_block(m) for m in (
        "simple", "hierarchical", "manual", "scotch", "metis", "zoltan",
        "multiLevel", "structured",
    )},
    "coeffs.dataFile": KeySchema(
        key="dataFile", label="Data file", description=_DATA_FILE,
        supported_in=_OPENCFD, required=True,
    ),
    "manualCoeffs.dataFile": KeySchema(
        key="dataFile", label="Data file", description=_DATA_FILE,
        supported_in=BOTH, required=True,
    ),
    "manual.dataFile": KeySchema(
        key="dataFile", label="Data file", description=_DATA_FILE,
        supported_in=(FOUNDATION_V14,), required=True,
    ),
    "dataFile": KeySchema(
        key="dataFile", label="Data file", description=_DATA_FILE,
        supported_in=(FOUNDATION_V7_V12, OPENCFD_SERIES), required=True,
        note=_TOP_LEVEL_NOTE,
    ),
    "zoltanCoeffs.lb_method": KeySchema(
        key="lb_method", label="Zoltan method",
        description=_LB_METHOD, supported_in=_FOUNDATION_10, default="graph",
    ),
    "zoltan.lb_method": KeySchema(
        key="lb_method", label="Zoltan method",
        description=_LB_METHOD, supported_in=(FOUNDATION_V14,), default="graph",
    ),
    "scotchCoeffs.processorWeights": entry(
        "processorWeights", "Processor weights", _PROCESSOR_WEIGHTS,
    ),
    "metisCoeffs.processorWeights": entry(
        "processorWeights", "Processor weights", _PROCESSOR_WEIGHTS,
    ),
    "coeffs.processorWeights": entry(
        "processorWeights", "Processor weights", _PROCESSOR_WEIGHTS,
        supported_in=_OPENCFD,
    ),
    "scotchCoeffs.strategy": entry(
        "strategy", "Strategy",
        "A scotch strategy string that overrides scotch's default partitioning "
        "strategy. For experts; leave it out.",
    ),
    "scotchCoeffs.writeGraph": entry(
        "writeGraph", "Write graph",
        "Write the graph scotch partitions to a file, for debugging.",
    ),

    # ── constraints ──────────────────────────────────────────────────────────
    "constraints": entry(
        "constraints", "Constraints",
        "Rules that keep certain cells together on one processor. Each entry is "
        "a named sub-dictionary with a type and that type's settings.",
    ),
    "constraints.*": entry(
        "*", "Constraint",
        "One constraint, under a name of your choosing; its type says what it "
        "keeps together.",
    ),
    "constraints.type": entry(
        "type", "Constraint type",
        "What this constraint keeps together.",
        choices=_CONSTRAINT_TYPES,
    ),
    "constraints.enabled": KeySchema(
        key="enabled", label="Enabled",
        description="Set to false to switch this constraint off without "
                    "deleting it.",
        supported_in=_OPENCFD, default="true",
    ),
    "constraints.zones": entry(
        "zones", "Face zones",
        "The faceZones to keep on one processor (preserveFaceZones); names or "
        "regular expressions.",
    ),
    "constraints.patches": entry(
        "patches", "Patches",
        "The patches whose two sides stay on one processor (preservePatches); "
        "names or regular expressions.",
    ),
    "constraints.sets": entry(
        "sets", "Face sets",
        "The faceSets for singleProcessorFaceSets, each with the processor to "
        "put it on (-1: wherever the set's first face lands).",
        supported_in=_OPENCFD,
    ),
    "constraints.singleProcessorFaceSets": entry(
        "singleProcessorFaceSets", "Face sets",
        "The faceSets to put on a single processor, each with the processor to "
        "put it on (-1: wherever the set's first face lands).",
        supported_in=(FOUNDATION_SERIES,),
        note="OpenCFD reads sets, and this key when sets is absent: an old "
             "spelling it still accepts.",
    ),

    # ── where the processor directories go ──────────────────────────────────
    "distributed": KeySchema(
        key="distributed", label="Distributed",
        description="yes if the processor directories are spread over several "
                    "disks or machines, listed in roots; no (the usual) if they "
                    "all sit in the case directory.",
        supported_in=BOTH, default="no",
    ),
    "roots": entry(
        "roots", "Roots",
        "With distributed yes: the root directory holding the case for each "
        "processor except the master (numberOfSubdomains - 1 entries), or a "
        "single directory used for all of them.",
    ),
    "regions": entry(
        "regions", "Per-region settings",
        "For a multi-region case: one sub-dictionary per region overriding "
        "numberOfSubdomains, method and coeffs for that region's mesh.",
        supported_in=_OPENCFD,
    ),
    "regions.*": entry(
        "*", "Region",
        "This region's own numberOfSubdomains, method and coeffs; anything left "
        "out is taken from the top level.",
        supported_in=_OPENCFD,
    ),
    "multiLevelCoeffs.*": entry(
        "*", "Level",
        "One level of the multiLevel decomposition, under a name of your "
        "choosing (level0, level1, …), with its own numberOfSubdomains and "
        "method. Levels are applied in the order written.",
    ),
}
