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
    assert notices == [f"{gate.label(REPO, REPO / 'models/flux/flux2.yaml')}: group #1: licence unknown"]


def test_non_native_kind_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0]["x-origin"].update(kind="custom"))
    assert any("x-origin.kind is not native" in p for p in run(tree))


def test_entry_without_origin_fails_outside_starter(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].pop("x-origin"))
    assert any("no x-origin" in p for p in run(tree))


def test_civitai_source_fails(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0].update(source="civitai:123"))
    assert any("Civitai source" in p for p in run(tree))


def line_of(path, needle):
    return next(n for n, line in enumerate(path.read_text().splitlines(), 1) if needle in line)


@pytest.mark.parametrize("text,rule,needle", [
    ("nsfw", "nsfw", "nsfw"),
    ("runs on the homelab", "homelab wording", "homelab"),
    ("mount /mnt/models", "local path", "/mnt/"),
    ("host nas.lan", "homelab host", "nas.lan"),
    ("10.0.0.5", "private address", "10.0.0.5"),
    ("keep in the hot cache", "budget or cache wording", "hot cache"),
    ("a budget tier", "budget or cache wording", "budget tier"),
])
def test_forbidden_text_fails_with_its_rule_and_line(tree, text, rule, needle):
    path = edit_lineage(tree, lambda d: d.update(summary=d["summary"] + "\n" + text))
    line = line_of(path, needle)
    assert f"{gate.label(tree, path)}:{line}: {rule}" in run(tree)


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
    line = line_of(path, prose.split("@")[0])
    found = run(tree)
    assert_safe(found, f"{gate.label(tree, path)}:{line}: names a repository or host that is not on sources.allowlist")


def test_source_field_off_the_allowlist_fails_at_its_field_even_when_quoted(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f'source: "hf:{PRIVATE_REPO}"')
    assert_safe(run(tree), f"{gate.label(tree, path)}: groups[0].files[0].source: names a repository")


def test_a_quoted_source_on_the_allowlist_passes(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f'source: "{first}"')
    assert run(tree) == []


def test_licence_link_off_the_allowlist_fails_at_its_field(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["x-license"][0]["source"]
    edit_text(path, f"source: {first}", f"source: https://huggingface.co/{PRIVATE_REPO}")
    assert_safe(run(tree), f"{gate.label(tree, path)}: groups[0].x-license[0].source: names a repository")


@pytest.mark.parametrize("name", ["locks/qwen.yaml", "comfy-lock.yaml"])
def test_lock_url_off_the_allowlist_fails_at_its_field(tree, name):
    path = tree / name
    first = yaml.safe_load(path.read_text())["models"][0]["url"]
    edit_text(path, first, f"https://huggingface.co/{PRIVATE_REPO}/resolve/abc/f.safetensors")
    assert_safe(run(tree), f"{gate.label(tree, path)}: models[0].url: names a repository")


def test_manifest_source_off_the_allowlist_fails_at_its_field(tree):
    path = tree / "comfy.yaml"
    first = yaml.safe_load(path.read_text())["models"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", f"source: gh:{PRIVATE_REPO}@v1")
    assert_safe(run(tree), "comfy.yaml: models[0].files[0].source: names a repository")


def test_source_in_no_known_form_fails(tree):
    path = lineage_path(tree)
    first = yaml.safe_load(path.read_text())["groups"][0]["files"][0]["source"]
    edit_text(path, f"source: {first}", "source: civitai-ish-thing")
    assert_safe(run(tree), f"{gate.label(tree, path)}: groups[0].files[0].source: not an hf:")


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
    assert run(tree) == ["locks/: a file that is not a published file"]


def test_unexpected_file_under_models_is_scanned_and_refused(tree):
    (tree / "models" / "notes.md").write_text("see /mnt/models\n")
    found = run(tree)
    notes = gate.label(tree, tree / "models" / "notes.md")
    assert "models/: a file that is not a published file" in found
    assert f"{notes}:1: local path" in found
    assert not any("notes" in p for p in found)


def test_facts_sidecar_fails(tree):
    (tree / "models" / "qwen" / "x.facts.yaml").write_text("a: 1\n")
    assert "models/: a facts sidecar is never published" in run(tree)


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
    assert "locks/: 1 file(s) with no profile of that name" in run(tree)


def test_profile_without_lock_fails(tree):
    (tree / "locks" / "qwen.yaml").unlink()
    found = run(tree)
    assert found == ["models/profiles.yaml: profile #%d has no lock of its name under locks/" % list(yaml.safe_load((tree / "models" / "profiles.yaml").read_text())).index("qwen")]
    assert "qwen" not in found[0].split("profile")[1]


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


def position(path, key):
    return list(yaml.safe_load(path.read_text())).index(key)


def test_a_violation_hidden_by_a_yaml_escape_is_found_on_the_decoded_text(tree):
    # "n\u0073fw" decodes to the forbidden word without ever spelling it in the file.
    path = lineage_path(tree)
    edit_text(path, "summary:", 'x-note: "n\\u0073fw"\nsummary:')
    found = run(tree)
    assert [p for p in found if "nsfw" in p] == [f"{gate.label(tree, path)}: <key #{position(path, 'x-note')}>: nsfw"]


def test_a_repository_link_hidden_by_a_yaml_escape_is_found_on_the_decoded_text(tree):
    path = lineage_path(tree)
    edit_text(path, "summary:", 'x-note: "https://hugging\\u0066ace.co/acme-private/secret-model"\nsummary:')
    found = run(tree)
    where = f"{gate.label(tree, path)}: <key #{position(path, 'x-note')}>"
    assert f"{where}: names a repository or host that is not on sources.allowlist" in found
    assert_safe(found, str(gate.label(tree, path)))


def test_a_catalog_name_used_as_a_mapping_key_is_reported_by_position(tree):
    path = lineage_path(tree)
    edit_text(path, "summary:", "summary-extra:\n  acme-private-key: see https://example.com/x\nsummary:")
    found = run(tree)
    assert any(": summary-extra" in p or "<key #" in p for p in found)
    assert not any("acme-private-key" in p for p in found)


def test_a_lineage_file_that_does_not_parse_is_reported_without_the_parser_message(tree):
    path = lineage_path(tree)
    path.write_text("groups: [unclosed acme-private-token\n")
    found = run(tree)
    assert f"{gate.label(tree, path)}: not valid YAML" in found
    assert not any("acme" in p or "line" in p.lower() for p in found)


def test_a_profile_without_a_lock_is_named_by_position_not_by_name(tree):
    p = tree / "models" / "profiles.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["acme-private-profile"] = list(doc["flux1"])
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    found = run(tree)
    assert found == [f"models/profiles.yaml: profile #{len(doc) - 1} has no lock of its name under locks/"]


def test_the_gate_stops_the_session_before_catalog_tests_that_could_print_a_value(tmp_path):
    # Seeds a violation into a copy of the tests and tree and runs a catalog test
    # file through the real conftest: pytest must exit at the gate, naming a position.
    import shutil
    import subprocess
    import sys
    for d in ("models", "locks", "tests", "docs"):
        shutil.copytree(REPO / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__", ".venv"))
    for f in ("comfy.yaml", "comfy-lock.yaml"):
        shutil.copy(REPO / f, tmp_path / f)
    lineage = next(p for p in sorted((tmp_path / "models" / "qwen").glob("*.yaml")) if p.name not in gate.RESERVED)
    edit_text(lineage, "summary:", "x-note: see https://example.com/acme-private\nsummary:")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/catalog/test_catalog.py", "-q", "-p", "no:cacheprovider"],
        cwd=tmp_path, capture_output=True, text=True,
    )
    out = result.stdout + result.stderr
    assert result.returncode == 1 and "publish gate failed before the catalog tests ran" in out
    assert "acme-private" not in out and "passed" not in out


def test_words_after_a_documentation_link_in_the_same_text_are_still_scanned(tree):
    path = lineage_path(tree)
    edit_text(path, "summary:", 'x-note: "https://docs.comfy.org/tutorials/x see https://huggingface.co/acme-private/secret-model and the homelab"\nsummary:')
    found = run(tree)
    where = f"{gate.label(tree, path)}: <key #{position(path, 'x-note')}>"
    assert f"{where}: names a repository or host that is not on sources.allowlist" in found
    assert f"{where}: homelab wording" in found
    assert_safe(found, gate.label(tree, path))


def test_a_documentation_link_alone_is_not_a_violation(tree):
    path = lineage_path(tree)
    edit_text(path, "summary:", 'x-note: "https://docs.comfy.org/tutorials/image/qwen/qwen-image"\nsummary:')
    assert run(tree) == []


@pytest.mark.parametrize("mutate,expect", [
    (lambda d: d.update(groups=5), "groups is not a list"),
    (lambda d: d["groups"].append("a string"), "group #%d: needs a name and a list of files"),
    (lambda d: d["groups"][0].update(files=["a string"]), "group #0, file #0: not a mapping"),
    (lambda d: d["groups"][0].update({"x-license": "oops"}), "group #0: x-license is not a list of mappings"),
    (lambda d: d["groups"][0]["files"][0].update({"x-origin": 3}), "group #0, file #0: x-origin is not a mapping"),
])
def test_valid_yaml_of_the_wrong_shape_is_reported_by_position_without_an_exception(tree, mutate, expect):
    path = lineage_path(tree)
    doc = yaml.safe_load(path.read_text())
    n = len(doc["groups"])
    mutate(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    found = run(tree)  # must not raise
    want = f"{gate.label(tree, path)}: " + (expect % n if "%d" in expect else expect)
    assert want in found


def test_profiles_that_is_not_a_mapping_is_reported_without_an_exception(tree):
    (tree / "models" / "profiles.yaml").write_text("- one\n- [two]\n")
    assert "models/profiles.yaml: not a mapping" in run(tree)


def test_a_file_name_the_gate_has_not_approved_never_appears_in_a_message(tree):
    folder = tree / "models" / "acme-private-family"
    folder.mkdir()
    (folder / "x.yaml").write_text("groups: 5\nsummary: see /mnt/models and https://example.com/a\n")
    found = run(tree)
    assert found and not any("acme" in p for p in found)


def test_files_option_lists_the_positions_a_message_uses(tree, capsys):
    assert gate.main(["gate.py", str(tree), "--files"]) == 0
    listed = dict(line.split("\t") for line in capsys.readouterr().out.splitlines())
    path = lineage_path(tree)
    n = gate.label(tree, path).split("#")[1]
    assert listed[n] == str(path.relative_to(tree))


def test_a_list_valued_origin_kind_is_reported_without_raising(tree):
    edit_lineage(tree, lambda d: d["groups"][0]["files"][0]["x-origin"].update(kind=["native"]))
    assert any("x-origin.kind is not a string" in p for p in run(tree))


@pytest.mark.parametrize("name, rule", [
    ("nsfw-extra", "nsfw"),
    ("homelab-extra", "homelab wording"),
    ("budget-extra", "budget or cache wording"),
    ("box.lan-extra", "homelab host"),
    ("10.0.0.5-extra", "private address"),
    ("civitai-extra", "mentions Civitai"),
])
def test_a_forbidden_word_in_a_file_name_fails_alone_and_the_name_is_never_printed(tree, name, rule):
    (tree / "models" / "qwen" / f"{name}.yaml").write_text("groups: []\n")
    found = run(tree)
    position = gate.label(tree, tree / "models" / "qwen" / f"{name}.yaml")
    assert found == [f"{position}: file name: {rule}"]
    assert not any(name in p for p in found)
