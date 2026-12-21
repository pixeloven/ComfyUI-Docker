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
- a link to anything but an allowlisted public host: a private repository is
  refused by being absent from that list, so its name never has to be written
  down in this public file;
- homelab hosts, paths, budget and cache wording;
- a group missing from, or extra to, the committed groups.allowlist;
- a profile or capability that names a group or profile the tree does not
  publish, and a lock file with no profile or a profile with no lock;
- a group without an x-license that names its source.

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

ALLOWED_KINDS = {"native"}

# The only places a published file may link to. A new public host is a reviewed
# edit of this tuple.
ALLOWED_URL_PREFIXES = (
    "https://huggingface.co/",
    "https://docs.comfy.org/",
    "https://comfyanonymous.github.io/ComfyUI_examples/",
    "https://github.com/xinntao/Real-ESRGAN",
    "https://github.com/kijai/ComfyUI-KJNodes",
)

# Matched case-insensitively against every published file.
FORBIDDEN_TEXT = {
    "nsfw": r"nsfw",
    "homelab wording": r"homelab|\bnas\b",
    "budget or cache wording": r"\bbudget\b|hot[- ]?cache|\bcache\b",
    "homelab host": r"\.(?:lan|home\.arpa|internal|svc)\b|cluster\.local|\blocalhost\b|\.ts\.net\b",
    "private address": r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?:\.\d{1,3})?\b",
    "local path": r"(?<![\w.])/(?:mnt|home|srv|Users|volume\d*)/",
}

URL = re.compile(r"https?://[^\s'\"<>)\]]+")


def published_files(root: pathlib.Path) -> list[pathlib.Path]:
    out = [p for p in sorted((root / "models").rglob("*")) if p.is_file()]
    for name in ("comfy.yaml", "comfy-lock.yaml"):
        if (root / name).is_file():
            out.append(root / name)
    out += sorted((root / "locks").glob("*.yaml"))
    return out


def lineage_files(root: pathlib.Path) -> list[pathlib.Path]:
    return [
        p for p in sorted((root / "models").rglob("*.yaml"))
        if p.name not in RESERVED
    ]


def load_groups(root: pathlib.Path) -> list[tuple[pathlib.Path, dict]]:
    out = []
    for p in lineage_files(root):
        for g in (yaml.safe_load(p.read_text()) or {}).get("groups") or []:
            out.append((p, g))
    return out


def facts_sidecars(root: pathlib.Path) -> list[str]:
    """Sidecars in the published tree. comfyctl's own test fixtures keep theirs."""
    found = [p for d in ("models", "locks") for p in (root / d).rglob("*.facts.yaml")]
    found += root.glob("*.facts.yaml")
    return sorted(str(p.relative_to(root)) for p in found)


def origin_problems(root: pathlib.Path) -> list[str]:
    out = []
    starter = root / "models" / "starter"
    for path, group in load_groups(root):
        for f in group.get("files") or []:
            where = f"{path.relative_to(root)}: group {group.get('name')!r}, {f.get('file')}"
            source = str(f.get("source", ""))
            if source.startswith("civitai:") or "civitai.com" in source:
                out.append(f"{where}: Civitai source")
            origin = f.get("x-origin")
            if origin is None:
                if starter not in path.parents:
                    out.append(f"{where}: no x-origin; only models/starter/ may carry entries without one")
            elif origin.get("kind") not in ALLOWED_KINDS:
                out.append(f"{where}: x-origin.kind is {origin.get('kind')!r}, not native")
    return out


def text_problems(root: pathlib.Path) -> list[str]:
    out = []
    for p in published_files(root):
        text = p.read_text()
        rel = p.relative_to(root)
        for what, pattern in FORBIDDEN_TEXT.items():
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                out.append(f"{rel}: {what}: {m.group(0)!r}")
        for url in URL.findall(text):
            if not url.startswith(ALLOWED_URL_PREFIXES):
                out.append(f"{rel}: link outside the allowed public hosts: {url}")
    # `civitai` as a word is fine in the auth map (a host to credential
    # mapping), and nowhere else in a lineage file.
    for p in lineage_files(root):
        if re.search(r"civitai", p.read_text(), re.IGNORECASE):
            out.append(f"{p.relative_to(root)}: mentions Civitai")
    return out


def license_problems(root: pathlib.Path) -> tuple[list[str], list[str]]:
    errors, unknown = [], []
    for path, group in load_groups(root):
        name = group.get("name")
        lic = group.get("x-license")
        if not lic:
            errors.append(f"{path.relative_to(root)}: group {name!r} has no x-license")
            continue
        for entry in lic:
            if not entry.get("id") or not str(entry.get("source", "")).startswith("https://"):
                errors.append(f"group {name!r}: x-license needs an id and an https source: {entry}")
            elif entry["id"] == "unknown":
                unknown.append(f"group {name!r}: licence unknown, source {entry['source']}")
    return errors, unknown


def allowlist_problems(root: pathlib.Path) -> list[str]:
    committed = (HERE / "groups.allowlist").read_text().split()
    actual = sorted(g["name"] for _, g in load_groups(root))
    if committed == actual:
        return []
    diff = difflib.unified_diff(committed, actual, "groups.allowlist", "models/", lineterm="", n=0)
    return ["group names differ from tests/catalog/groups.allowlist (edit it in the same change):"
            + "".join("\n    " + line for line in diff)]


def boundary_problems(root: pathlib.Path) -> list[str]:
    models = root / "models"
    groups = {g["name"] for _, g in load_groups(root)}
    profiles = yaml.safe_load((models / "profiles.yaml").read_text()) or {}
    caps = yaml.safe_load((models / "capabilities.yaml").read_text()) or {}
    out = []
    for name, members in profiles.items():
        for m in members:
            if m not in groups and m not in profiles:
                out.append(f"profile {name!r} names {m!r}, which this tree does not publish")
    for name, spec in caps.items():
        for p in spec.get("profiles") or []:
            if p not in profiles and p not in groups:
                out.append(f"capability {name!r} names {p!r}, which this tree does not publish")
    locks = {p.stem for p in (root / "locks").glob("*.yaml")}
    for p in sorted(locks - set(profiles)):
        out.append(f"locks/{p}.yaml has no profile of that name")
    for p in sorted(set(profiles) - locks):
        out.append(f"profile {p!r} has no locks/{p}.yaml")
    return out


def problems(root: pathlib.Path) -> tuple[list[str], list[str]]:
    """(problems, notices) for the tree at `root`."""
    found = [f"{s}: a facts sidecar is never published" for s in facts_sidecars(root)]
    found += origin_problems(root)
    found += text_problems(root)
    lic_errors, unknown = license_problems(root)
    found += lic_errors
    found += allowlist_problems(root)
    found += boundary_problems(root)
    return found, unknown


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[1] if len(argv) > 1 else HERE.parents[1]).resolve()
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
