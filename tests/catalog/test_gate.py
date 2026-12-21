"""The publish gate must stay quiet on the real tree and fail on each thing it exists to keep out.

Intent: the scope pick "only the 150 tutorial-native references" and the hard
rule that nothing private enters this public repository. Each case seeds one
violation into a copy of the tree and expects the gate's specific complaint,
not just any failure.
"""

import pathlib

import gate
import pytest
import yaml
from comfyctl.cli import app
from typer.testing import CliRunner

REPO = gate.HERE.parents[1]
PRIVATE_REPO = "acme-private/secret-model"


def run(root):
    found, _ = gate.problems(root)
    return found


def edit_lineage(root, fn):
    path = next(p for p in sorted((root / "models" / "qwen").glob("*.yaml")) if p.name not in gate.RESERVED)
    doc = yaml.safe_load(path.read_text())
    fn(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    return path


def comfyctl(*args):
    return CliRunner().invoke(app, ["fetch", *args, "--output", "plain"])


def test_published_tree_is_clean():
    assert run(REPO) == []


def test_only_unknown_licence_is_flagged_and_names_a_position_not_a_value():
    _, notices = gate.problems(REPO)
    assert notices == ["models/flux/flux2.yaml: group #1: licence unknown"]


def test_non_native_kind_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0]["x-origin"].update(kind="custom"))
    assert any("x-origin.kind is not native" in p for p in run(tree))


def test_entry_without_origin_fails_outside_starter(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].pop("x-origin"))
    assert any("no x-origin" in p for p in run(tree))


def test_civitai_source_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].update(source="civitai:123"))
    assert any("Civitai source" in p for p in run(tree))


@pytest.mark.parametrize("text,rule", [
    ("nsfw", "nsfw"),
    ("runs on the homelab", "homelab wording"),
    ("mount /mnt/models", "local path"),
    ("host nas.lan", "homelab host"),
    ("10.0.0.5", "private address"),
    ("keep in the hot cache", "budget or cache wording"),
    ("a budget tier", "budget or cache wording"),
])
def test_forbidden_text_fails_with_its_rule(tree, text, rule):
    path = edit_lineage(tree, lambda d: d.update(summary=d["summary"] + "\n" + text))
    found = [p for p in run(tree) if rule in p]
    assert found and all(str(path.relative_to(tree)) in p for p in found)


def test_forbidden_text_is_never_echoed(tree):
    edit_lineage(tree, lambda d: d.update(summary=d["summary"] + "\nbazzite-secret-box.lan"))
    found = run(tree)
    assert found and not any("bazzite" in p for p in found)


def lineage_path(root):
    return next(p for p in sorted((root / "models" / "qwen").glob("*.yaml")) if p.name not in gate.RESERVED)


def edit_text(path, old, new):
    text = path.read_text()
    assert old in text, old
    path.write_text(text.replace(old, new, 1))


def assert_safe(found, location):
    hits = [p for p in found if p.startswith(location)]
    assert hits, (location, found)
    assert not any("acme" in p or "secret-model" in p for p in found)


@pytest.mark.parametrize("prose", [
    f"https://huggingface.co/{PRIVATE_REPO}", f"https://github.com/{PRIVATE_REPO}",
    "https://example.com/model", f"gh:{PRIVATE_REPO}@v1",
])
def test_repository_off_the_allowlist_in_prose_fails_with_its_line(tree, prose):
    path = edit_lineage(tree, lambda d: d.update(summary=d["summary"] + "\n" + prose))
    assert_safe(run(tree), f"{path.relative_to(tree)}:")


def test_source_field_off_the_allowlist_fails_at_its_field_even_when_quoted(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f'source: "hf:{PRIVATE_REPO}"')
    assert_safe(run(tree), f"{path.relative_to(tree)}: groups[0].files[0].source: names a repository")


def test_a_quoted_source_on_the_allowlist_passes(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f'source: "{first}"')
    assert run(tree) == []


def test_licence_link_off_the_allowlist_fails_at_its_field(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["x-license"][0]["source"]
    edit_text(path, f"source: {first}", f"source: https://huggingface.co/{PRIVATE_REPO}")
    assert_safe(run(tree), f"{path.relative_to(tree)}: groups[0].x-license[0].source: names a repository")


@pytest.mark.parametrize("name", ["locks/qwen.yaml", "comfy-lock.yaml"])
def test_lock_url_off_the_allowlist_fails_at_its_field(tree, name):
    path = tree / name
    first = yaml.safe_load(path.read_text())["models"][0]["url"]
    edit_text(path, first, f"https://huggingface.co/{PRIVATE_REPO}/resolve/abc/f.safetensors")
    assert_safe(run(tree), f"{name}: models[0].url: names a repository")


def test_manifest_source_off_the_allowlist_fails_at_its_field(tree):
    path = tree / "comfy.yaml"
    first = yaml.safe_load(path.read_text())["models"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f"source: gh:{PRIVATE_REPO}@v1")
    assert_safe(run(tree), "comfy.yaml: models[0].files[0].source: names a repository")


def test_source_in_no_known_form_fails(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", "source: civitai-ish-thing")
    assert_safe(run(tree), f"{path.relative_to(tree)}: groups[0].files[0].source: not an hf:")


def test_messages_name_positions_not_catalog_values(tree):
    path = lineage_path(tree)
    doc = yaml.safe_load(path.read_text())
    group = doc["groups"][0]["name"]
    doc["groups"][0]["files"][0]["x-origin"]["kind"] = "custom"
    doc["groups"][0].pop("x-license")
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    found = run(tree)
    assert found and not any(group in p or doc["groups"][0]["files"][0]["file"] in p for p in found)


def test_allowed_repository_with_a_different_name_on_the_same_host_fails(tree):
    # A public repository's owner does not make its sibling public.
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].update(source="hf:Comfy-Org/Not-On-The-List"))
    assert any("sources.allowlist" in p for p in run(tree))


def test_unexpected_file_under_locks_fails(tree):
    (tree / "locks" / "nested").mkdir()
    (tree / "locks" / "nested" / "notes.txt").write_text("hello\n")
    assert any("locks/nested/notes.txt: not a published file" in p for p in run(tree))


def test_unexpected_file_under_models_is_scanned_and_refused(tree):
    (tree / "models" / "notes.md").write_text("see /mnt/models\n")
    found = run(tree)
    assert any("models/notes.md: not a published file" in p for p in found)
    assert any("models/notes.md:1: local path" in p for p in found)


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


def test_group_without_licence_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0].pop("x-license"))
    assert any("no x-license" in p for p in run(tree))


def test_lock_without_profile_fails(tree):
    (tree / "locks" / "orphan.yaml").write_text("files: []\n")
    assert any("locks/orphan.yaml has no profile" in p for p in run(tree))


def test_profile_without_lock_fails(tree):
    (tree / "locks" / "qwen.yaml").unlink()
    assert any("profile 'qwen' has no locks/qwen.yaml" in p for p in run(tree))


# A reference to something the tree does not publish is comfyctl's to refuse
# (tests/catalog/check.sh runs it over the published files alone); this pins that
# the gate relies on it rather than on a copy of the check.
def test_profile_naming_an_unpublished_group_fails_comfyctl_check(tree):
    p = tree / "models" / "profiles.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["flux1"].append("not-published")
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert comfyctl("build", str(tree / "models"), "-O", str(tree / "comfy.yaml")).exit_code == 0
    out = comfyctl("check", str(tree / "comfy.yaml"), str(tree / "comfy-lock.yaml"))
    assert out.exit_code == 1 and "not-published" in out.output


def test_capability_naming_an_unpublished_profile_fails_comfyctl_check(tree):
    p = tree / "models" / "capabilities.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["image-t2i-flux1"]["profiles"] = ["not-published"]
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert comfyctl("build", str(tree / "models"), "-O", str(tree / "comfy.yaml")).exit_code == 0
    out = comfyctl("check", str(tree / "comfy.yaml"), str(tree / "comfy-lock.yaml"))
    assert out.exit_code == 1 and "not-published" in out.output
