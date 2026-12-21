"""Publish gate for the model catalog.

This repository is public, and the catalog under models/ is the public half of a
larger private one. The gate fails a change that lets something private, or
something outside the published scope, into the files a consumer reads:
models/, comfy.yaml, comfy-lock.yaml and locks/.

    python tests/catalog/gate.py [repo root]      # exit 0 clean, 1 with problems

What it refuses, and why each is here:

- a file entry whose x-origin.kind is not `native` (only the starter lineage
  may carry entries with no x-origin at all), because the scope is the files
  ComfyUI's own workflow templates load;
- a Civitai source, an `nsfw` mention, any *.facts.yaml sidecar;
- a source, card link or lock URL naming a repository that is not on
  sources.allowlist. Every repository name on a public host is checked, not only
  the host, because a private repository sits on the same host as a public one;
  a repository is approved by being listed, so no private name is ever written
  down here;
- a link to docs.comfy.org or the ComfyUI examples site outside those two prefixes;
- homelab hosts, paths, budget and cache wording;
- a group missing from, or extra to, the committed groups.allowlist;
- a file in the published tree that has no place there: only models/ sources,
  comfy.yaml, comfy-lock.yaml and one locks/<profile>.yaml per profile;
- a group without an x-license that names its source.

Whether a profile or capability names something the tree does not publish is
`comfyctl fetch check`'s job (tests/catalog/check.sh runs it over the published
files alone), so it is not repeated here.

A message names the file and the rule, never the rejected value: this runs in a
public repository's logs, and the value is what was meant to stay out.

An unknown licence is not an error: it is reported as a notice, because the
catalog flags an unknown rather than guessing one.
"""

from __future__ import annotations

import difflib
import os
import pathlib
import re
import sys

import yaml

HERE = pathlib.Path(__file__).resolve().parent
RESERVED = ("profiles.yaml", "capabilities.yaml", "_meta.yaml")
SIDE_FILES = ("header.txt", "lock-header.txt")

ALLOWED_KINDS = {"native"}

# Links to documentation, not to model repositories. A new public host is a
# reviewed edit of this tuple.
DOC_PREFIXES = (
    "https://docs.comfy.org/",
    "https://comfyanonymous.github.io/ComfyUI_examples/",
)

DOC_URL = re.compile(r"(?:%s)[^\s'\"<>)\]]*" % "|".join(re.escape(p) for p in DOC_PREFIXES))

# Matched case-insensitively against every published file.
FORBIDDEN_TEXT = {
    "nsfw": r"nsfw",
    "homelab wording": r"homelab|\bnas\b",
    "budget or cache wording": r"\bbudget\b|hot[- ]?cache|\bcache\b",
    "homelab host": r"\.(?:lan|home\.arpa|internal|svc)\b|cluster\.local|\blocalhost\b|\.ts\.net\b",
    "private address": r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?:\.\d{1,3})?\b",
    "local path": r"(?<![\w.])/(?:mnt|home|srv|Users|volume\d*)/",
}

URL = re.compile(r"https?://[^\s'\"<>)\]]*[^\s'\"<>)\]:]")
# `hf:owner/repo` and `gh:owner/repo@tag` are the manifest's source shorthands.
SHORT = re.compile(r"(?<![\w/.:-])(hf|gh):([^\s'\"<>)\],@]+)")


# Files whose names are fixed by the format; every other file is named by its position,
# because a name under models/ or locks/ is catalog content the gate has not yet approved.
FIXED_NAMES = frozenset({
    "comfy.yaml", "comfy-lock.yaml", "models/profiles.yaml", "models/capabilities.yaml",
    "models/_meta.yaml", "models/header.txt", "models/lock-header.txt",
})


def label(root: pathlib.Path, path: pathlib.Path) -> str:
    """How a message names a file: its path if the format fixes it, else its place in the sorted file list.

    `gate.py --files` prints the list locally, to find the file.
    """
    rel = path.relative_to(root)
    if rel.as_posix() in FIXED_NAMES:
        return rel.as_posix()
    files = published_files(root)
    return f"{rel.parts[0]}/ file #{files.index(path)}" if path in files else f"{rel.parts[0]}/ unlisted file"


def read(path: pathlib.Path) -> str:
    return path.read_text(errors="replace")


def approved_sources() -> set[str]:
    return {
        line.strip() for line in (HERE / "sources.allowlist").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }


def repo_keys(text: str) -> list[tuple[int, str]]:
    """(line number, `hf:owner/repo` or `gh:owner/repo`) for every repository the text names."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rest in SHORT.findall(line):
            out.append((n, f"{kind}:" + "/".join(rest.split("/")[:2])))
        for url in URL.findall(line):
            if url.startswith(DOC_PREFIXES):
                continue
            m = re.match(r"https://(huggingface\.co|github\.com)/([^/?#]+)/([^/?#]+)", url)
            if m:
                kind = "hf" if m.group(1) == "huggingface.co" else "gh"
                out.append((n, f"{kind}:{m.group(2)}/{m.group(3)}"))
            else:
                out.append((n, "other-host"))
    return out


def inventory_problems(root: pathlib.Path) -> list[str]:
    """Nothing but the published files may sit where a consumer reads."""
    out = []
    for p in sorted((root / "models").rglob("*")) + sorted((root / "locks").rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if p.name.endswith(".facts.yaml"):
            out.append(f"{rel.parts[0]}/: a facts sidecar is never published")
        elif rel.parts[0] == "locks":
            # one lock per profile, directly under locks/
            if p.parent != root / "locks" or p.suffix != ".yaml":
                out.append(f"{rel.parts[0]}/: a file that is not a published file")
        elif not (p.suffix == ".yaml" or (p.parent == root / "models" and p.name in SIDE_FILES)):
            out.append(f"{rel.parts[0]}/: a file that is not a published file")
    if any(root.glob("*.facts.yaml")):
        out.append("repository root: a facts sidecar is never published")
    return sorted(set(out))


def published_files(root: pathlib.Path) -> list[pathlib.Path]:
    out = [p for p in sorted((root / "models").rglob("*")) if p.is_file()]
    out += [p for p in sorted((root / "locks").rglob("*")) if p.is_file()]
    for name in ("comfy.yaml", "comfy-lock.yaml"):
        if (root / name).is_file():
            out.append(root / name)
    return out


def lineage_files(root: pathlib.Path) -> list[pathlib.Path]:
    return [
        p for p in sorted((root / "models").rglob("*.yaml"))
        if p.name not in RESERVED
    ]


def load_yaml(path: pathlib.Path):
    """The decoded document, or None when it does not parse (reported once, by yaml_problems)."""
    try:
        return yaml.safe_load(read(path))
    except yaml.YAMLError:
        return None


def well_formed_groups(path: pathlib.Path):
    """(position, group) for each group whose shape the other checks can walk; shape_problems names the rest."""
    doc = load_yaml(path)
    groups = doc.get("groups") if isinstance(doc, dict) else None
    for i, g in enumerate(groups if isinstance(groups, list) else []):
        if isinstance(g, dict) and isinstance(g.get("name"), str) and isinstance(g.get("files"), list):
            yield i, {**g, "files": [f for f in g["files"] if isinstance(f, dict)]}


def load_groups(root: pathlib.Path) -> list[tuple[pathlib.Path, dict]]:
    return [(p, g) for p in lineage_files(root) for _, g in well_formed_groups(p)]


def indexed_groups(root: pathlib.Path) -> list[tuple[pathlib.Path, int, dict]]:
    """Groups with their position in their file: a message names a position, never a catalog value."""
    return [(p, i, g) for p in lineage_files(root) for i, g in well_formed_groups(p)]


def shape_problems(root: pathlib.Path) -> list[str]:
    """Valid YAML of the wrong shape, reported before any check walks it."""
    out = []
    for p in lineage_files(root):
        doc = load_yaml(p)
        if doc is None:
            continue
        where = label(root, p)
        groups = doc.get("groups") if isinstance(doc, dict) else None
        if not isinstance(groups, list):
            out.append(f"{where}: groups is not a list")
            continue
        for i, g in enumerate(groups):
            if not (isinstance(g, dict) and isinstance(g.get("name"), str) and isinstance(g.get("files"), list)):
                out.append(f"{where}: group #{i}: needs a name and a list of files")
                continue
            for j, f in enumerate(g["files"]):
                if not isinstance(f, dict):
                    out.append(f"{where}: group #{i}, file #{j}: not a mapping")
            lic = g.get("x-license")
            if lic is not None and not (isinstance(lic, list) and all(isinstance(e, dict) for e in lic)):
                out.append(f"{where}: group #{i}: x-license is not a list of mappings")
    for name in ("profiles.yaml", "capabilities.yaml"):
        path = root / "models" / name
        if path.is_file() and not isinstance(load_yaml(path), dict):
            out.append(f"models/{name}: not a mapping")
    return out


def origin_problems(root: pathlib.Path) -> list[str]:
    out = []
    starter = root / "models" / "starter"
    for path, gi, group in indexed_groups(root):
        for fi, f in enumerate(group.get("files") or []):
            where = f"{label(root, path)}: group #{gi}, file #{fi}"
            source = str(f.get("source", ""))
            if source.startswith("civitai:") or "civitai.com" in source:
                out.append(f"{where}: Civitai source")
            origin = f.get("x-origin")
            if origin is not None and not isinstance(origin, dict):
                out.append(f"{where}: x-origin is not a mapping")
            elif origin is None:
                if starter not in path.parents:
                    out.append(f"{where}: no x-origin; only models/starter/ may carry entries without one")
            elif not isinstance(origin.get("kind"), str):
                out.append(f"{where}: x-origin.kind is not a string")
            elif origin["kind"] not in ALLOWED_KINDS:
                out.append(f"{where}: x-origin.kind is not native")
    return out


def source_key(value: str) -> str | None:
    """`hf:owner/repo`, `gh:owner/repo` or `other-host` for a decoded source or URL; None when it is neither."""
    keys = repo_keys(value)
    if len(keys) == 1 and (SHORT.fullmatch(value.split("@")[0]) or URL.fullmatch(value)):
        return keys[0][1]
    return None


# The structural keys of the manifest, lock and lineage formats. Any other
# mapping key (a profile, capability or group name, a file name) is catalog
# content, so a location names its position instead.
KNOWN_KEYS = frozenset({
    "groups", "files", "models", "source", "url", "file", "name", "type", "as", "path", "sha256",
    "x-license", "x-origin", "kind", "id", "tutorials", "summary", "description", "profiles", "requires",
    "capabilities", "auth", "version", "revision", "tags", "title", "workflows", "templates", "link",
})


def walk(node, path=""):
    """(location, key, value) for every string under a `source` or `url` key, and every URL used as a key."""
    if isinstance(node, dict):
        for i, (k, v) in enumerate(node.items()):
            label = str(k) if k in KNOWN_KEYS else f"<key #{i}>"
            here = f"{path}.{label}" if path else label
            if k in ("source", "url") and isinstance(v, str):
                yield here, k, v
            elif isinstance(k, str) and URL.match(k):
                yield here, "key", k
            yield from walk(v, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


def strings(node, path=""):
    """(location, text) for every decoded string, keys included."""
    if isinstance(node, dict):
        for i, (k, v) in enumerate(node.items()):
            label = str(k) if k in KNOWN_KEYS else f"<key #{i}>"
            here = f"{path}.{label}" if path else label
            if isinstance(k, str):
                yield f"{here} (key)", k
            yield from strings(v, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def decoded_problems(root: pathlib.Path) -> list[str]:
    """The text rules again, on what the YAML decodes to, so an escape or a folded line cannot hide a violation."""
    approved = approved_sources()
    out = []
    for p in published_files(root):
        if p.suffix != ".yaml":
            continue
        rel = label(root, p)
        doc = load_yaml(p)
        if doc is None and read(p).strip():
            out.append(f"{rel}: not valid YAML")
            continue
        for where, text in strings(doc):
            # Only the documentation link itself is exempt, not the words around it.
            text = DOC_URL.sub(" ", text)
            for what, pattern in FORBIDDEN_TEXT.items():
                if re.search(pattern, text, re.IGNORECASE):
                    out.append(f"{rel}: {where}: {what}")
            if re.search(r"civitai", text, re.IGNORECASE) and "(key)" not in where and not where.startswith("auth"):
                out.append(f"{rel}: {where}: mentions Civitai")
            for _, key in repo_keys(text):
                if key not in approved:
                    out.append(f"{rel}: {where}: names a repository or host that is not on sources.allowlist")
    return sorted(set(out))


def source_problems(root: pathlib.Path) -> list[str]:
    """Every repository a published file names must be one the allowlist approves.

    Checked twice: on the decoded fields (so quoting and escaping cannot hide a
    source), and on the text (so a link in prose cannot).
    """
    approved = approved_sources()
    out = []
    for p in published_files(root):
        if p.suffix != ".yaml":
            continue
        rel = label(root, p)
        doc = load_yaml(p)
        if doc is None:
            continue
        for where, kind, value in walk(doc):
            key = source_key(value)
            if key is None:
                out.append(f"{rel}: {where}: not an hf:, gh: or https source")
            elif key not in approved:
                out.append(f"{rel}: {where}: names a repository or host that is not on sources.allowlist")
    for p in published_files(root):
        rel = label(root, p)
        for n, key in repo_keys(read(p)):
            if key not in approved:
                out.append(f"{rel}:{n}: names a repository or host that is not on sources.allowlist")
    return sorted(set(out))


def name_problems(root: pathlib.Path) -> list[str]:
    """The text rules on each published file's relative name; the name itself is never printed."""
    out = []
    for p in published_files(root):
        name = p.relative_to(root).as_posix()
        for what, pattern in FORBIDDEN_TEXT.items():
            if re.search(pattern, name, re.IGNORECASE):
                out.append(f"{label(root, p)}: file name: {what}")
        if re.search(r"civitai", name, re.IGNORECASE):
            out.append(f"{label(root, p)}: file name: mentions Civitai")
    return out


def text_problems(root: pathlib.Path) -> list[str]:
    out = name_problems(root)
    for p in published_files(root):
        text = read(p)
        rel = label(root, p)
        for what, pattern in FORBIDDEN_TEXT.items():
            for m in re.finditer(pattern, text, re.IGNORECASE):
                line = text.count("\n", 0, m.start()) + 1
                out.append(f"{rel}:{line}: {what}")
    # `civitai` as a word is fine in the auth map (a host to credential
    # mapping), and nowhere else in a lineage file.
    for p in lineage_files(root):
        if re.search(r"civitai", read(p), re.IGNORECASE):
            out.append(f"{label(root, p)}: mentions Civitai")
    return out


def license_problems(root: pathlib.Path) -> tuple[list[str], list[str]]:
    errors, unknown = [], []
    for path, gi, group in indexed_groups(root):
        where = f"{label(root, path)}: group #{gi}"
        lic = group.get("x-license")
        if not lic:
            errors.append(f"{where}: no x-license")
            continue
        for entry in lic if isinstance(lic, list) else []:
            if not isinstance(entry, dict):
                continue
            if not entry.get("id") or not str(entry.get("source", "")).startswith("https://"):
                errors.append(f"{where}: x-license needs an id and an https source")
            elif entry["id"] == "unknown":
                unknown.append(f"{where}: licence unknown")
    return errors, unknown


def allowlist_problems(root: pathlib.Path) -> list[str]:
    committed = set((HERE / "groups.allowlist").read_text().split())
    actual = [g["name"] for _, g in load_groups(root)]
    out = []
    if len(actual) != len(set(actual)):
        out.append("a group name is used twice")
    extra = len(set(actual) - committed)
    missing = len(committed - set(actual))
    if extra or missing:
        out.append(f"groups differ from tests/catalog/groups.allowlist: {extra} not listed, {missing} listed but absent "
                   "(compare locally; edit the allowlist in the same change)")
    return out


def lock_pairing_problems(root: pathlib.Path) -> list[str]:
    """One lock per profile and one profile per lock; comfyctl checks their contents."""
    loaded = load_yaml(root / "models" / "profiles.yaml")
    ordered = list(loaded) if isinstance(loaded, dict) else []
    profiles = set(ordered)
    locks = {p.stem for p in (root / "locks").glob("*.yaml")}
    orphans = len(locks - profiles)
    out = [f"locks/: {orphans} file(s) with no profile of that name"] if orphans else []
    out += [f"models/profiles.yaml: profile #{i} has no lock of its name under locks/"
            for i, p in enumerate(ordered) if p not in locks]
    return out


def problems(root: pathlib.Path) -> tuple[list[str], list[str]]:
    """(problems, notices) for the tree at `root`."""
    found = inventory_problems(root)
    found += shape_problems(root)
    found += origin_problems(root)
    found += source_problems(root)
    found += decoded_problems(root)
    found += text_problems(root)
    lic_errors, unknown = license_problems(root)
    found += lic_errors
    found += allowlist_problems(root)
    found += lock_pairing_problems(root)
    return found, unknown


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--files"]
    root = pathlib.Path(args[0] if args else HERE.parents[1]).resolve()
    if "--files" in argv:
        # The key to the `file #n` positions in a message; for a local run, not CI.
        for n, p in enumerate(published_files(root)):
            print(f"{n}\t{p.relative_to(root)}")
        return 0
    found, unknown = problems(root)
    on_actions = "GITHUB_ACTIONS" in os.environ
    for line in unknown:
        print(f"::notice::{line}" if on_actions else f"notice: {line}")
    for line in found:
        print(f"::error::{line}" if on_actions else f"FAIL: {line}")
    if found:
        print(f"publish gate: {len(found)} problem(s)")
        return 1
    print(f"publish gate: clean ({len(unknown)} licence(s) flagged unknown)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
