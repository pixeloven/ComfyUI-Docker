"""Facts about the published catalog.

Intent: the captain's scope pick of exactly the 150 tutorial-native references;
the four starter profiles keep their names and groups; capability names use the
documented vocabulary (docs/user-guides/model-catalog.md).
"""

import re

import gate
import yaml

REPO = gate.HERE.parents[1]
DOC = (REPO / "docs/user-guides/model-catalog.md").read_text()
STARTER = {"preview", "image", "image-fast", "everything"}
MEDIA = {"image", "video", "audio", "3d", "utility"}


def files():
    return [f for _, g in gate.load_groups(REPO) for f in g.get("files") or []]


def test_exactly_150_native_references():
    native = [f for f in files() if (f.get("x-origin") or {}).get("kind") == "native"]
    assert len(native) == 150


def test_only_three_non_native_files_all_in_the_starter_set():
    rest = [(p, f["file"]) for p, g in gate.load_groups(REPO) for f in g["files"]
            if "x-origin" not in f]
    assert len(rest) == 3
    assert all("starter" in p.parts for p, _ in rest)


def test_every_file_is_defined_once():
    keys = [(f["source"], f["file"]) for f in files()]
    assert len(keys) == len(set(keys))


def test_starter_profiles_are_published():
    profiles = yaml.safe_load((REPO / "models/profiles.yaml").read_text())
    assert STARTER <= set(profiles)


def test_starter_groups_unchanged():
    starter = yaml.safe_load((REPO / "models/starter/default.yaml").read_text())
    assert [g["name"] for g in starter["groups"]] == [
        "qwen-image", "qwen-image-lightning", "real-esrgan", "preview-decoders"
    ]


def documented_tasks():
    return set(re.findall(r"^\| `([a-z0-9]+)` \|", DOC, re.M))


def test_capability_names_use_the_documented_vocabulary():
    caps = yaml.safe_load((REPO / "models/capabilities.yaml").read_text())
    tasks = documented_tasks()
    used = set()
    for name in caps:
        media, task = name.split("-")[:2]
        assert media in MEDIA, name
        assert task in tasks, name
        used.add(task)
    assert tasks == used, f"documented but unused: {tasks - used}"


def test_every_generate_capability_has_its_modes_documented():
    caps = yaml.safe_load((REPO / "models/capabilities.yaml").read_text())
    for name in (n for n in caps if n.split("-")[1] == "generate"):
        assert f"`{name}`" in DOC, name
