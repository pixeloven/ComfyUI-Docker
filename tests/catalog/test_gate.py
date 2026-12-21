"""The publish gate must stay quiet on the real tree and fail on each thing it exists to keep out.

Intent: the captain's scope pick, "only the 150 tutorial-native references", and
the hard rule that nothing private enters this public repository.
"""

import pathlib

import gate
import pytest
import yaml

REPO = gate.HERE.parents[1]


def run(root):
    found, _ = gate.problems(root)
    return found


def edit_lineage(root, fn):
    path = next(p for p in sorted((root / "models" / "qwen").glob("*.yaml")) if p.name not in gate.RESERVED)
    doc = yaml.safe_load(path.read_text())
    fn(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    return path


def test_published_tree_is_clean():
    assert run(REPO) == []


def test_only_unknown_licence_is_flagged_as_a_notice():
    _, notices = gate.problems(REPO)
    assert len(notices) == 1 and "flux2-loras" in notices[0]


def test_non_native_kind_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0]["x-origin"].update(kind="custom"))
    assert any("not native" in p for p in run(tree))


def test_entry_without_origin_fails_outside_starter(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].pop("x-origin"))
    assert any("no x-origin" in p for p in run(tree))


def test_civitai_source_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].update(source="civitai:123"))
    assert any("Civitai" in p for p in run(tree))


@pytest.mark.parametrize("text", [
    "nsfw", "runs on the homelab", "see https://example.com/private", "mount /mnt/models",
    "host nas.lan", "10.0.0.5", "keep in the hot cache", "a budget tier",
])
def test_forbidden_text_fails(tree, text):
    edit_lineage(tree, lambda d: d.update(summary=d["summary"] + "\n" + text))
    assert run(tree), text


def test_facts_sidecar_fails(tree):
    (tree / "models" / "qwen" / "x.facts.yaml").write_text("a: 1\n")
    assert any("facts sidecar" in p for p in run(tree))


def test_group_added_without_allowlist_fails(tree):
    def add(d):
        g = dict(d["groups"][0])
        g["name"] = "extra-group"
        d["groups"].append(g)
    edit_lineage(tree, add)
    assert any("groups.allowlist" in p for p in run(tree))


def test_profile_naming_unpublished_group_fails(tree):
    p = tree / "models" / "profiles.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["image"].append("not-published")
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert any("not-published" in x for x in run(tree))


def test_capability_naming_unpublished_profile_fails(tree):
    p = tree / "models" / "capabilities.yaml"
    doc = yaml.safe_load(p.read_text())
    next(iter(doc.values()))["profiles"] = ["not-published"]
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert any("not-published" in x for x in run(tree))


def test_group_without_licence_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0].pop("x-license"))
    assert any("no x-license" in p for p in run(tree))


def test_lock_without_profile_fails(tree):
    (tree / "locks" / "orphan.yaml").write_text("files: []\n")
    assert any("orphan" in p for p in run(tree))
