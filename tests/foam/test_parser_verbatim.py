# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""`#{ … #}` verbatim blocks: one `code` entry each, the file around them intact."""
from __future__ import annotations

from _parser_helpers import find_child

from foam.parser import OpenFoamParser
from foam.writer import write_root
from model.tree_model import FoamTreeModel

_CONTROL_DICT = """\
application simpleFoam;

functions
{
    report
    {
        type coded;
        libs (utilityFunctionObjects);
        name report;

        codeExecute
        #{
            const volScalarField& p = mesh().lookupObject<volScalarField>("p");
            if (p.size()) { Info<< "max p " << max(p).value() << endl; } // ;}
        #};
    }
}

endTime 100;
"""


def _parse(text):
    parser = OpenFoamParser(text)
    return parser, parser.parse()


def test_code_entry_parses_and_the_rest_of_the_file_with_it():
    parser, root = _parse(_CONTROL_DICT)
    assert parser.errors == []
    report = find_child(find_child(root, "functions"), "report")
    code = find_child(report, "codeExecute")
    assert code.node_type == "code"
    assert code.value.startswith("#{\n") and code.value.endswith("#}")
    assert "// ;}" in code.value  # kept line for line, comment included
    # Before, the code's `}` closed `report` and everything after was lost.
    assert find_child(root, "endTime").value == 100


def test_untouched_file_writes_back_unchanged():
    _, root = _parse(_CONTROL_DICT)
    assert write_root(root) == _CONTROL_DICT


def test_editing_a_sibling_keeps_the_code_verbatim():
    _, root = _parse(_CONTROL_DICT)
    report = find_child(find_child(root, "functions"), "report")
    name = find_child(report, "name")
    name.value = "report2"
    name.modified = True
    out = write_root(root)
    assert "name report2;" in out
    assert find_child(report, "codeExecute").value + ";" in out


def test_regenerated_code_entry_is_written_as_it_was_read():
    _, root = _parse(_CONTROL_DICT)
    code = find_child(find_child(find_child(root, "functions"), "report"), "codeExecute")
    code.modified = True
    code.raw_text = ""
    reparsed = OpenFoamParser(write_root(root)).parse()
    again = find_child(find_child(find_child(reparsed, "functions"), "report"), "codeExecute")
    assert again.value == code.value


def test_eval_verbatim_is_a_code_entry():
    parser, root = _parse("a 2;\nn #eval #{ round($a / 3) #};\nb 1;\n")
    assert parser.errors == []
    n = find_child(root, "n")
    assert (n.node_type, n.value) == ("code", "#eval #{ round($a / 3) #}")
    assert find_child(root, "b").value == 1


def test_code_stream_value_holding_a_verbatim_block():
    text = "x #codeStream { code #{ os << 1; #}; };\ny 2;\n"
    parser, root = _parse(text)
    assert parser.errors == []
    assert find_child(root, "x").node_type == "code"
    assert write_root(root) == text


def test_code_shows_on_one_line_and_is_not_editable_in_the_tree():
    _, root = _parse(_CONTROL_DICT)
    code = find_child(find_child(find_child(root, "functions"), "report"), "codeExecute")
    model = FoamTreeModel(root)
    shown = model._display_value(code)
    assert "\n" not in shown and shown.startswith("#{ const volScalarField&")
    assert not model._is_value_editable(code)
