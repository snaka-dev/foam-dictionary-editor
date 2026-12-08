# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Shinji NAKAGAWA
"""turbulenceProperties as a legacy fallback that still works.

Foundation renamed it momentumTransport at v8 but momentumTransportModel's
readModelDict still falls back to it in every release since, so its keys'
`Foundation v7` tags must not read as "not read on Foundation 12". The keys
keep their tags; the Detail pane and the file list say the rest.
"""
from __future__ import annotations

import schemas
from schemas import legacy_fallback
from ui.panels.detail_panel import _legacy_fallback_text
from ui.panels.file_list_panel import _make_item


def test_the_fallback_is_known_by_file_name():
    assert legacy_fallback("/c/constant/turbulenceProperties") == ("momentumTransport", 8)
    # A phase suffix carries over, as IOobject::groupName builds both names.
    assert legacy_fallback("/c/constant/turbulenceProperties.air") == (
        "momentumTransport.air", 8)
    assert legacy_fallback("/c/constant/momentumTransport") is None
    assert legacy_fallback("/c/system/controlDict") is None
    assert legacy_fallback(None) is None


def test_foundation_keys_say_it_and_opencfd_only_keys_do_not():
    path = "/c/constant/turbulenceProperties"
    sim = schemas.schema_for_file_key(path, "simulationType", None)
    line = _legacy_fallback_text(path, sim)
    assert "momentumTransport" in line and "8" in line
    # The keys keep their tags: this is a note, not support.
    k_eps = schemas.schema_for_file_key(path, "Cmu", "kEpsilonCoeffs", "RAS")
    assert k_eps is not None and "Foundation v7" in k_eps.supported_in
    assert _legacy_fallback_text(path, k_eps)
    opencfd_only = next(
        s for s in schemas._registry._file_key_schemas["turbulenceProperties"].values()
        if s.supported_in and all(t.startswith("OpenCFD") for t in s.supported_in))
    assert _legacy_fallback_text(path, opencfd_only) == ""
    # momentumTransport is the current name: nothing to add there.
    assert _legacy_fallback_text("/c/constant/momentumTransport", sim) == ""


def test_the_file_list_tooltip_says_it(qapp, tmp_path):
    item = _make_item(str(tmp_path / "constant" / "turbulenceProperties"))
    assert "legacy fallback" in item.toolTip()
    other = _make_item(str(tmp_path / "constant" / "momentumTransport"))
    assert "legacy fallback" not in other.toolTip()
