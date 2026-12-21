"""Facts about the published catalog.

Intent: the captain's scope pick of exactly the 150 tutorial-native references;
the four starter profiles keep their names, groups and lock labels; capability
names use the documented vocabulary (docs/user-guides/model-catalog.md); and a
named workflow's profile installs the files that workflow loads.
"""

import re

import gate
import yaml

REPO = gate.HERE.parents[1]
DOC = (REPO / "docs/user-guides/model-catalog.md").read_text()
MEDIA = {"image", "video", "audio", "3d", "utility"}

# The default set's profile names. What each downloads is pinned by starter_locks.yaml,
# which is the contract; the group split behind it may change.
STARTER_PROFILES = ["preview", "image", "image-fast", "everything"]
# Its lock labels, which a deployment may match on.
STARTER_TYPES = {
    "qwen_image_2512_fp8_e4m3fn.safetensors": "diffusion_model",
    "qwen_2.5_vl_7b_fp8_scaled.safetensors": "text_encoder",
    "qwen_image_vae.safetensors": "vae",
    "Qwen-Image-Lightning-4steps-V1.0.safetensors": "lora",
}


def yml(rel):
    return yaml.safe_load((REPO / rel).read_text())


def files():
    return [f for _, g in gate.load_groups(REPO) for f in g.get("files") or []]


def lock_names(profile):
    return {e["model"] for e in yml(f"locks/{profile}.yaml")["models"]}


def lock_keys(profile):
    """(repository, file) of every download a profile's lock names."""
    out = set()
    for e in yml(f"locks/{profile}.yaml")["models"]:
        m = re.match(r"https://huggingface\.co/([^/]+/[^/]+)/resolve/[^/]+/(.*)", e["url"])
        if m:
            out.add(m.groups())
    return out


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


def test_starter_profiles_keep_their_names():
    assert set(STARTER_PROFILES) <= set(yml("models/profiles.yaml"))


def test_starter_profiles_download_what_they_always_did():
    # Intent: split the shared Qwen files into their own groups "and keep starter
    # profile downloads unchanged". starter_locks.yaml is the 6.2.0 lock content.
    pinned = yml("tests/catalog/starter_locks.yaml")
    assert list(pinned) == STARTER_PROFILES  # a dropped row would otherwise drop its coverage
    for profile, want in pinned.items():
        got = [{"model": e["model"], "sha256": e["hashes"][0]["hash"], "path": e["paths"][0]["path"],
                "type": e["type"]} for e in yml(f"locks/{profile}.yaml")["models"]]
        assert got == want, profile


def test_starter_files_keep_their_lock_labels():
    for name in ("comfy-lock.yaml", "locks/image-fast.yaml"):
        by_name = {e["model"]: e["type"] for e in yml(name)["models"]}
        for model, label in STARTER_TYPES.items():
            assert by_name[model] == label, (name, model)


def test_capability_requirements_name_labels_the_files_carry():
    # comfyctl checks this as a union per capability; this names the one place
    # a starter label (singular) and a catalog label (plural) meet.
    caps = yml("models/capabilities.yaml")
    assert caps["image-t2i-qwen-2512"]["requires"] == ["diffusion_model", "text_encoder", "vae", "lora"]


def documented_tasks():
    return set(re.findall(r"^\| `([a-z0-9]+)` \|", DOC.split("## Capability names")[-1].split("Modes the same")[0], re.M))


def test_capability_names_use_the_documented_vocabulary():
    caps = yml("models/capabilities.yaml")
    tasks = documented_tasks()
    used = set()
    for name in caps:
        media, task = name.split("-")[:2]
        assert media in MEDIA, name
        assert task in tasks, name
        used.add(task)
    assert tasks == used, f"documented but unused: {tasks - used}"


def modes_table():
    section = DOC.split("Modes the same files serve")[1].split("\n\n")[0]
    rows = {}
    for line in section.splitlines():
        m = re.match(r"\|\s*((?:`[^`|]+`(?:,\s*)?)+)\s*\|\s*(\S.*?)\s*\|$", line)
        if m:
            for name in re.findall(r"`([^`]+)`", m.group(1)):
                rows[name] = m.group(2)
    return rows


def test_modes_table_lists_exactly_the_generate_capabilities():
    caps = yml("models/capabilities.yaml")
    generate = {n for n in caps if n.split("-")[1] == "generate"}
    assert set(modes_table()) == generate


def test_fl2va_entry_documents_both_modes():
    row = modes_table()["video-generate-minimax-h3-fast-int8"]
    assert "text to video" in DOC and "Text to Video" in row and "Image to Video" in row


def native_files_loaded_by(template):
    return {(f["source"][3:], f["file"]) for f in files()
            if template in (f.get("x-origin") or {}).get("templates", [])}


WORKFLOWS = yml("tests/catalog/workflows.yaml")


def test_every_template_is_classified_once():
    named = {t for f in files() for t in (f.get("x-origin") or {}).get("templates", [])}
    both = set(WORKFLOWS["workflows"]) & set(WORKFLOWS["outside"])
    assert both == set()
    assert named == set(WORKFLOWS["workflows"]) | set(WORKFLOWS["outside"])


def test_each_in_scope_workflow_installs_every_file_it_loads():
    caps = yml("models/capabilities.yaml")
    for template, cap in WORKFLOWS["workflows"].items():
        fetched = set().union(*(lock_keys(p) for p in caps[cap]["profiles"]))
        assert native_files_loaded_by(template) <= fetched, (template, cap)


def test_named_workflows_resolve_to_their_own_capability():
    # The ones the first review found pointing at the wrong or no install set.
    wf = WORKFLOWS["workflows"]
    assert wf["image_qwen_Image_2512_controlnet"] == "image-control-qwen-2512"
    assert wf["image_qwen_image_2_1_t2i"] == "image-t2i-qwen-2.1"
    assert wf["image_qwen_image_2_1_image_edit"] == "image-edit-qwen-2.1"
    assert wf["flux_fill_inpaint_example"] == "image-inpaint-flux1-fill"
    assert wf["flux_fill_outpaint_example"] == "image-inpaint-flux1-fill"
    assert wf["utility_void_video_inpainting"] == "utility-inpaint-void"
    assert wf["video_wan2_2_14B_s2v"] == "video-a2v-wan22-s2v-fp8"
    assert wf["video_wan_vace_flf2v"] == "video-flf2v-wan21-vace-14b-fp16"
    assert wf["video_minimax_h3_t2v"] == "video-generate-minimax-h3-fl2va-int8"
    assert wf["video_minimax_h3_r2v"] == "video-generate-minimax-h3-ref2va-int8"
    assert wf["utility_sam3d_body"] == "utility-pose-sam3d-body"
    assert wf["image_qwen_image_instantx_inpainting_controlnet"] == "image-control-qwen"
    assert wf["utility_image_segment_sam3"] == wf["utility_video_segment_sam3"] == "utility-segment-sam3"
    assert wf["utility_birefnet_remove_background"] == "utility-segment-birefnet"
    assert wf["utility_moge_depth_estimation"] == wf["3d_moge_perspective_to_mesh"] == "utility-geometry-moge2"
    assert wf["llm_qwen3_text_gen"] == "utility-prompt-qwen3"
    assert wf["llm_qwen3vl_text_gen"] == "utility-prompt-qwen3vl"
    assert wf["image_flux2_klein_image_edit_4b_base"] == "image-edit-flux2-klein"


# HARM-21: capability names are workflow-first, and the plan takes their task
# words from Comfy's own template tags. tests/catalog/pinned_templates.yaml holds each
# in-scope workflow's tags from the pinned template package; the table in the doc
# maps a tag to a task word. A mapping the tags do not support is a reviewed
# exception with its reason, never silently accepted.
TAGS = yml("tests/catalog/pinned_templates.yaml")


def tag_tasks():
    section = DOC.split("## Capability names")[-1].split("Modes the same")[0]
    out = {}
    for m in re.finditer(r"^\| `([a-z0-9]+)` \| ([^|]+) \| [^|]+ \|$", section, re.M):
        if m.group(1) != "generate":
            for tag in m.group(2).split(","):
                out.setdefault(tag.strip(), set()).add(m.group(1))
    return out


# `generate` is one entry serving several video modes (doc, "Modes the same files
# serve"): it fits a template tagged with any of those modes.
GENERATE_TAGS = {"Text to Video", "Image to Video", "FLF2V", "Audio to Video", "Reference to Video",
                 "Video to Video", "Motion Control", "ControlNet"}


def task_misfits(workflows, tags, exceptions):
    table = tag_tasks()
    out = []
    for template, cap in workflows.items():
        task = cap.split("-")[1]
        have = tags.get(template)
        if have is None:
            out.append((template, cap))
            continue
        fits = task in {t for tag in have for t in table.get(tag, ())} or (task == "generate" and bool(GENERATE_TAGS & set(have)))
        if not fits and exceptions.get(template, {}).get("task") != task:
            out.append((template, cap))
    return out


def test_every_workflow_is_installed_by_a_capability_whose_task_its_tags_support():
    assert task_misfits(WORKFLOWS["workflows"], TAGS["tags"], TAGS["exceptions"]) == []


def test_every_task_exception_is_still_needed_and_has_a_reason():
    table = tag_tasks()
    for template, exc in TAGS["exceptions"].items():
        cap = WORKFLOWS["workflows"][template]
        assert exc["task"] == cap.split("-")[1] and exc["reason"].strip(), template
        have = set(TAGS["tags"][template])
        task = exc["task"]
        assert task not in {t for tag in have for t in table.get(tag, ())}, f"{template}: the tags now support it"
        assert not (task == "generate" and GENERATE_TAGS & have), template


def test_the_task_guard_rejects_a_wrong_mapping_for_any_workflow():
    # Adverse cases: templates the earlier ID-substring rule never matched, and the
    # review's own examples, each mapped to a capability of another task; and a
    # template with no recorded tags.
    wf = dict(WORKFLOWS["workflows"])
    wrong = {
        "image_flux2_fp8": "utility-upscale-seedvr2",
        "video_humo": "image-t2i-qwen",
        "text_to_video_wan": "video-flf2v-wan21-720p-14b-fp16",
        "utility_moge_depth_estimation": "utility-pose-sam3d-body",
        "llm_qwen3_text_gen": "image-t2i-flux2-klein",
        "utility_image_segment_sam3": "utility-inpaint-void",
    }
    got = task_misfits({**wf, **wrong}, TAGS["tags"], TAGS["exceptions"])
    assert set(got) >= set(wrong.items())
    assert task_misfits({"image_flux2_fp8": "image-t2i-flux2"}, {}, {}) == [("image_flux2_fp8", "image-t2i-flux2")]


def test_original_qwen_edit_and_flux_depth_install_what_the_catalog_has_and_disclose_the_rest():
    caps = yml("models/capabilities.yaml")
    out = WORKFLOWS["outside"]
    assert out["image_qwen_image_edit"] == ["Qwen-Image-Edit-Lightning-4steps-V1.0-bf16.safetensors"]
    assert out["flux_depth_lora_example"] == ["lotus-depth-d-v1-1.safetensors", "vae-ft-mse-840000-ema-pruned.safetensors"]
    for template, cap in (("image_qwen_image_edit", "image-edit-qwen"), ("flux_depth_lora_example", "image-control-flux1")):
        fetched = set().union(*(lock_keys(p) for p in caps[cap]["profiles"]))
        assert native_files_loaded_by(template) <= fetched
        assert f"`{cap}`" in DOC and out[template][0] in DOC


def fetched_by(profile):
    return {file for _, file in lock_keys(profile)}


def test_only_the_qwen_2512_workflows_fetch_the_2512_checkpoint():
    ckpt = "split_files/diffusion_models/qwen_image_2512_fp8_e4m3fn.safetensors"
    profiles = yml("models/profiles.yaml")
    holders = {p for p in profiles if ckpt in fetched_by(p)}
    assert holders == {"image", "image-fast", "everything", "qwen-gen-2512", "qwen-control-2512"}


def test_the_two_minimax_workflows_do_not_fetch_each_others_checkpoint():
    fl, ref = "minimax_h3_fl2va_pruned_int8_convrot.safetensors", "minimax_h3_ref2va_pruned_int8_convrot.safetensors"
    a = {f.rsplit("/", 1)[-1] for f in fetched_by("minimax-h3-fl2va-int8")}
    b = {f.rsplit("/", 1)[-1] for f in fetched_by("minimax-h3-ref2va-int8")}
    assert fl in a and ref not in a and ref in b and fl not in b


def test_every_native_file_is_in_a_profile_a_capability_names():
    caps = yml("models/capabilities.yaml")
    fetched = set()
    for spec in caps.values():
        for p in spec["profiles"]:
            fetched |= lock_keys(p)
    native = {(f["source"][3:], f["file"]) for f in files()
              if (f.get("x-origin") or {}).get("kind") == "native"}
    assert native - fetched == set(), "native files only the full lock reaches"


def test_profile_names_do_not_alias_each_other():
    # One public name per set of files: a second name is a second promise
    # VERSIONING.md would hold to the same major-version rule.
    profiles = yml("models/profiles.yaml")

    def expand(n):
        return sorted(set(sum((expand(m) if m in profiles else [m] for m in profiles[n]), [])))

    by_set = {}
    for n in profiles:
        by_set.setdefault(tuple(expand(n)), []).append(n)
    dups = [v for v in by_set.values() if len(v) > 1]
    assert dups == [["image-fast", "everything"]]


def test_flux_fill_and_kontext_do_not_fetch_each_others_checkpoint():
    fill, kontext = "flux1-fill-dev.safetensors", "split_files/diffusion_models/flux1-dev-kontext_fp8_scaled.safetensors"
    assert fill in fetched_by("flux1-fill") and kontext not in fetched_by("flux1-fill")
    assert kontext in fetched_by("flux1-edit") and fill not in fetched_by("flux1-edit")


def test_a_file_a_lock_installs_is_not_listed_as_a_prerequisite():
    # The InstantX control weights are installed by name (a manifest `as`), so a
    # template that loads them is not waiting on the user for them.
    installed = {pathlib_name for pathlib_name in
                 (f.get("as") or f["file"].rsplit("/", 1)[-1] for f in files())}
    listed = {name for names in WORKFLOWS["outside"].values() for name in names}
    assert listed & installed == set()


def test_every_lock_entry_is_at_the_commit_the_manifest_pins():
    # `fetch check` verifies install paths and hash presence, not that a lock URL
    # reflects the manifest's pin, so a stale same-path entry would pass it.
    manifest = yml("comfy.yaml")
    wanted = {(f["source"][3:], f["file"]): f.get("revision") for g in manifest["models"] for f in g["files"]
              if f["source"].startswith("hf:")}
    seen = set()
    for lock in [yml("comfy-lock.yaml")] + [yml(p) for p in sorted(str(p.relative_to(REPO)) for p in (REPO / "locks").glob("*.yaml"))]:
        for e in lock["models"]:
            m = re.match(r"https://huggingface\.co/([^/]+/[^/]+)/resolve/([^/]+)/(.*)", e["url"])
            if not m:
                continue
            key = (m.group(1), m.group(3))
            if key not in wanted:  # a renamed upstream repository is recorded under its manifest name
                continue
            seen.add(key)
            pin = wanted[key]
            assert re.fullmatch("[0-9a-f]{40}", m.group(2)), key
            if pin and re.fullmatch("[0-9a-f]{40}", pin):
                assert m.group(2) == pin, key
    assert seen == set(wanted)


def installed_folders():
    return {f.get("as") or f["file"].rsplit("/", 1)[-1]: f["install"].strip("/").split("/")[-1] for f in files()}


def folder_misfits(loaders, exceptions, installed):
    out = []
    for template, names in loaders.items():
        for name, folders in names.items():
            if folders != [installed[name]] and name not in exceptions.get(template, {}).get("names", []):
                out.append((template, name))
    return out


def test_every_file_is_installed_where_the_pinned_templates_load_it_from():
    assert folder_misfits(TAGS["loaders"], TAGS["directory_exceptions"], installed_folders()) == []


def test_each_folder_exception_is_real_and_disclosed():
    installed = installed_folders()
    for template, exc in TAGS["directory_exceptions"].items():
        for name in exc["names"]:
            assert TAGS["loaders"][template][name] != [installed[name]], f"{template}: no longer differs"
            assert name in DOC, name


def test_the_folder_guard_rejects_a_file_installed_in_the_wrong_folder():
    installed = dict(installed_folders())
    name = "qwen_image_vae.safetensors"
    assert installed[name] == "vae"
    installed[name] = "checkpoints"
    got = folder_misfits(TAGS["loaders"], TAGS["directory_exceptions"], installed)
    assert got and all(n == name for _, n in got)
