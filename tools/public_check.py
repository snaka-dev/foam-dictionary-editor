#!/usr/bin/env python3
"""Check what a public release copy would publish.

A repository is developed in one place and published as a copy of its
tracked files. This script answers two questions about that copy, from one
file list, so the list published and the list scanned cannot differ:

  which files would it publish?     --list   (input for rsync --files-from)
  does any of them say too much?    default

The rules are not in this file. They are read from a fenced block in a
rules file inside the repository, which the rules must exclude from the
copy. The script therefore contains no forbidden text and can itself be
published. Block format, one rule a line ('#' lines and blank lines are
ignored):

    ```public-copy
    exclude <glob>
        Not published. Matched against the repo-relative path by segment:
        '*' and '?' stay inside one segment, '**' spans any number of them.
        '*.patch' is therefore root-only; '**/*.patch' is everywhere.
    deny <name> <regex>
        Forbidden in any published file. Case-sensitive unless the regex
        says otherwise, e.g. with a leading (?i).
    allow <path> | <exact text> | <count> | <reason>
        A frozen exception. The fields are separated by ' | ' (with the
        spaces), so the exact text may itself contain a bare '|'. A finding
        on a line of <path> is excused only where it lies inside <exact
        text>, and <exact text> must occur in <path> exactly <count> times:
        a new identical line fails, and an entry whose text has gone or
        changed is reported as stale.
    ```

Exit codes: 0 clean, 1 findings or stale/mismatched exceptions,
3 no rules (rules file or block missing, e.g. in the public copy itself,
which does not carry the rules file), 2 usage or malformed rules.

    public_check.py <repo> --rules <file>               scan the publish list
    public_check.py <repo> --rules <file> --list        print the publish list
    public_check.py <repo> --rules <file> --rev <commit>
                                    scan a commit's tree, not the working
                                    tree (a pre-push hook in the public
                                    clone, with --rules pointing at the
                                    development repo's rules file)
    public_check.py <repo> --rules <file> --files F...  also scan F (text
                                    published outside the tree, such as a
                                    release announcement)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

FENCE = "```public-copy"

EXIT_CLEAN, EXIT_FINDINGS, EXIT_USAGE, EXIT_NO_RULES = 0, 1, 2, 3


class NoRules(Exception):
    """The rules file or its block is absent."""


class BadRules(Exception):
    """The block exists but cannot be read."""


@dataclass
class Allow:
    path: str
    text: str
    count: int
    reason: str


@dataclass
class Rules:
    exclude: list[str] = field(default_factory=list)
    deny: list[tuple[str, re.Pattern[str]]] = field(default_factory=list)
    allow: list[Allow] = field(default_factory=list)


@dataclass
class Finding:
    label: str
    line: int
    rule: str
    hit: str


def parse_rules(text: str, source: str = "rules") -> Rules:
    start = text.find(FENCE)
    if start < 0:
        raise NoRules(f"{source}: no {FENCE} block")
    lines = text[start + len(FENCE) :].splitlines()[1:]
    end = next((i for i, ln in enumerate(lines) if ln.strip() == "```"), None)
    if end is None:
        raise BadRules(f"{source}: the {FENCE} block is not closed")
    rules = Rules()
    for n, raw in enumerate(lines[:end], 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        verb, _, rest = line.partition(" ")
        rest = rest.strip()
        if verb == "exclude" and rest:
            rules.exclude.append(rest)
        elif verb == "deny" and " " in rest:
            name, _, rx = rest.partition(" ")
            try:
                rules.deny.append((name, re.compile(rx.strip())))
            except re.error as e:
                raise BadRules(f"{source}: deny {name}: {e}") from e
        elif verb == "allow" and rest.count(" | ") >= 3:
            path, text_, count, reason = (p.strip() for p in rest.split(" | ", 3))
            if not (path and text_ and reason and count.isdigit() and int(count) > 0):
                raise BadRules(f"{source}: allow line {n} needs path | exact text | count | reason")
            rules.allow.append(Allow(path, text_, int(count), reason))
        else:
            raise BadRules(f"{source}: cannot read rule line {n}: {raw!r}")
    if not rules.deny:
        raise BadRules(f"{source}: the {FENCE} block has no deny rule")
    return rules


def load_rules(repo: Path, rules_file: str) -> Rules:
    """Rules from rules_file: repo-relative, or a path elsewhere (a public
    clone carries no rules, so its checks read the development repo's).
    The file must exclude itself, judged relative to its own repository."""
    path = repo / rules_file  # an absolute rules_file replaces repo
    if not path.is_file():
        raise NoRules(f"no rules file {rules_file} in {repo}")
    rules = parse_rules(path.read_text(encoding="utf-8"), rules_file)
    if not excluded(_own_relpath(path), rules.exclude):
        raise BadRules(f"{rules_file} holds the rules but is not excluded from the copy")
    return rules


def _own_relpath(path: Path) -> str:
    """path relative to the top of the git repository holding it."""
    top = subprocess.run(
        ["git", "-C", str(path.resolve().parent), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not top:
        return path.name
    return path.resolve().relative_to(Path(top).resolve()).as_posix()


def _glob_regex(glob: str) -> re.Pattern[str]:
    parts: list[str] = []
    segs = glob.split("/")
    for i, seg in enumerate(segs):
        last = i == len(segs) - 1
        if seg == "**":
            parts.append(".*" if last else "(?:[^/]+/)*")
            continue
        rx = ""
        for ch in seg:
            rx += "[^/]*" if ch == "*" else "[^/]" if ch == "?" else re.escape(ch)
        parts.append(rx if last else rx + "/")
    return re.compile("".join(parts) + r"\Z")


def excluded(path: str, patterns: list[str]) -> bool:
    return any(_glob_regex(g).match(path) for g in patterns)


def publish_list(repo: Path, rules: Rules) -> list[str]:
    """The one file list: tracked files minus excludes."""
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], check=True, capture_output=True).stdout
    files = [f for f in out.decode("utf-8").split("\0") if f]
    return [f for f in files if not excluded(f, rules.exclude)]


def _inside(line: str, start: int, end: int, text: str) -> bool:
    i = line.find(text)
    while i >= 0:
        if i <= start and end <= i + len(text):
            return True
        i = line.find(text, i + 1)
    return False


def scan_text(label: str, text: str, rules: Rules) -> list[Finding]:
    allows = [a.text for a in rules.allow if a.path == label]
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        for name, rx in rules.deny:
            for m in rx.finditer(line):
                if any(_inside(line, m.start(), m.end(), t) for t in allows):
                    continue
                found.append(Finding(label, n, name, m.group(0)))
    return found


def read_text(path: Path) -> str | None:
    """Text of a regular file; None for a symlink (never followed), a
    directory or a binary file."""
    if path.is_symlink() or not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None
    return None if "\0" in text else text


def _blob_text(data: bytes) -> str | None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return None if "\0" in text else text


def rev_texts(repo: Path, rev: str) -> list[tuple[str, str | None]]:
    """Every file of a commit's tree as (path, text or None for binary).
    Symlinks (mode 120000) and submodules are left out; nothing is read
    from the working tree."""
    out = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "-z", rev], check=True, capture_output=True
    ).stdout.decode("utf-8")
    entries = []
    for rec in out.split("\0"):
        if not rec:
            continue
        meta, _, path = rec.partition("\t")
        mode, kind, sha = meta.split()
        if kind == "blob" and mode != "120000":
            entries.append((path, sha))
    if not entries:
        return []
    batch = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input="".join(f"{sha}\n" for _, sha in entries).encode(),
        check=True,
        capture_output=True,
    ).stdout
    result: list[tuple[str, str | None]] = []
    pos = 0
    for path, _ in entries:
        nl = batch.index(b"\n", pos)
        size = int(batch[pos:nl].split()[2])
        data = batch[nl + 1 : nl + 1 + size]
        pos = nl + 1 + size + 1  # the blob is followed by a newline
        result.append((path, _blob_text(data)))
    return result


def check_rev(
    repo: Path,
    rules: Rules,
    rev: str,
    extra: list[str] | None = None,
    pairs: list[tuple[str, str | None]] | None = None,
) -> tuple[list[Finding], list[str]]:
    """check() over a commit's tree rather than the working tree. Excludes
    do not filter here: a published tree should hold no excluded file, so
    one that is present is itself a finding. pairs, when given, is
    rev_texts(repo, rev) already read."""
    if pairs is None:
        pairs = rev_texts(repo, rev)
    present = [Finding(p, 0, "excluded-file", p) for p, _ in pairs if excluded(p, rules.exclude)]
    findings, problems = _scan_all([(p, t) for p, t in pairs if t is not None], rules, extra)
    return present + findings, problems


def check(
    repo: Path, rules: Rules, files: list[str], extra: list[str] | None = None
) -> tuple[list[Finding], list[str]]:
    """(findings, problems with allow entries) over files plus extra."""
    pairs = [(rel, read_text(repo / rel)) for rel in files]
    return _scan_all([(p, t) for p, t in pairs if t is not None], rules, extra)


def _scan_all(
    pairs: list[tuple[str, str]], rules: Rules, extra: list[str] | None
) -> tuple[list[Finding], list[str]]:
    findings: list[Finding] = []
    seen: dict[str, str] = {}
    for rel, text in pairs:
        seen[rel] = text
        findings += scan_text(rel, text, rules)
    for f in extra or []:
        body = read_text(Path(f))
        if body is None:
            raise BadRules(f"cannot read {f} as text")
        seen[f] = body
        findings += scan_text(f, body, rules)
    problems = []
    for a in rules.allow:
        n = seen[a.path].count(a.text) if a.path in seen else 0
        if n == 0:
            problems.append(f"stale allow entry (text no longer in {a.path}): {a.text}")
        elif n != a.count:
            problems.append(f"allow entry expects {a.count} occurrence(s) in {a.path}, found {n}: {a.text}")
    return findings, problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo")
    ap.add_argument(
        "--rules",
        required=True,
        help="file holding the public-copy block: repo-relative, or a path to another "
        "repository's (it must exclude itself there)",
    )
    ap.add_argument(
        "--rev",
        help="scan this commit's tree instead of the working tree (for a pre-push hook); "
        "an excluded file present in it is a finding",
    )
    ap.add_argument("--list", action="store_true", help="print the publish list and exit")
    ap.add_argument("--files", nargs="*", default=[], help="extra files to scan (published outside the tree)")
    a = ap.parse_args(argv)
    repo = Path(a.repo)

    try:
        rules = load_rules(repo, a.rules)
        if a.rev:
            if a.list:
                raise BadRules("--list and --rev do not combine")
            pairs = rev_texts(repo, a.rev)  # read once: scanned and counted
            findings, problems = check_rev(repo, rules, a.rev, a.files, pairs)
            count = len(pairs)
        else:
            files = publish_list(repo, rules)
            if a.list:
                print("\n".join(files))
                return EXIT_CLEAN
            findings, problems = check(repo, rules, files, a.files)
            count = len(files)
    except NoRules as e:
        print(f"public_check: no rules, nothing checked: {e}", file=sys.stderr)
        return EXIT_NO_RULES
    except BadRules as e:
        print(f"public_check: {e}", file=sys.stderr)
        return EXIT_USAGE
    except subprocess.CalledProcessError as e:
        print(f"public_check: git failed: {' '.join(map(str, e.cmd))}", file=sys.stderr)
        return EXIT_USAGE

    for f in findings:
        print(f"{f.label}:{f.line}: {f.rule}: {f.hit}")
    for p in problems:
        print(p)
    if findings or problems:
        print(
            f"public_check: {len(findings)} finding(s), {len(problems)} exception problem(s)", file=sys.stderr
        )
        return EXIT_FINDINGS
    print(f"public_check: clean ({count} files)")
    return EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
