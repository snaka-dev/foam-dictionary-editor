# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Where an entry taken from another tree goes in this one.

Deciding is kept apart from doing: the plan changes nothing, so a caller can
refuse, or find there is nothing to do, before it records an undo step or
touches the tree.
"""
from __future__ import annotations

import dataclasses

from foam.nodes import FoamNode

# Why an entry cannot be adopted.
NOT_A_DICTIONARY = "not_a_dictionary"   # something on its path is not a dictionary here
ALREADY_PRESENT = "already_present"     # a nameless entry with the same content exists


@dataclasses.dataclass
class AdoptionPlan:
    """What adopting one entry would do.

    ``parent`` is the deepest dictionary on the entry's path that exists;
    ``missing`` names the dictionaries to create under it, outermost first.
    ``existing`` is the entry to overwrite, None to insert a copy.
    """

    path: list[str]
    parent: FoamNode
    missing: list[str] = dataclasses.field(default_factory=list)
    existing: FoamNode | None = None
    refusal: str = ""
    # What to call the entry in a message: its name, or its text when nameless.
    leaf_key: str = ""


def plan_adoption(root: FoamNode, entry: FoamNode) -> AdoptionPlan:
    """Plan bringing *entry* (a node of another tree) into the tree under *root*."""
    # The named ancestors of the entry. Nameless ones are skipped, and so is
    # the entry itself, which may be nameless (a "#includeFunc ..." directive).
    path: list[str] = []
    ancestor = entry.parent
    while ancestor is not None and ancestor.parent is not None:
        if ancestor.name:
            path.append(ancestor.name)
        ancestor = ancestor.parent
    path.reverse()

    plan = AdoptionPlan(path=path, parent=root, leaf_key=entry.name or str(entry.value))
    for depth, key in enumerate(path):
        found = next((c for c in plan.parent.children if c.name == key), None)
        if found is None:
            # An enclosing block (functions {}, say) this tree does not have yet.
            plan.missing = path[depth:]
            return plan
        if found.node_type != "dictionary":
            plan.refusal = NOT_A_DICTIONARY
            return plan
        plan.parent = found

    if entry.name:
        plan.existing = next((c for c in plan.parent.children if c.name == entry.name), None)
    elif any(
        # By content, never by the empty name: that would take the first
        # nameless sibling, whatever it says.
        not c.name and c.node_type == entry.node_type and c.value == entry.value
        for c in plan.parent.children
    ):
        plan.refusal = ALREADY_PRESENT
    return plan
