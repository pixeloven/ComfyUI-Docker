"""Facts about the published catalog.

Intent: the captain's scope pick of exactly the 150 tutorial-native references;
the four starter profiles keep their names, groups and lock labels; capability
names use the documented vocabulary (docs/user-guides/model-catalog.md); and a
named workflow's profile installs the files that workflow loads.
"""

import copy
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


def manifest_files_by_path():
    """Every manifest file entry keyed by the path it installs to."""
    out = {}
    for g in yml("comfy.yaml")["models"]:
        for f in g["files"]:
            name = f.get("as") or f["file"].rsplit("/", 1)[-1]
            out[f["install"].rstrip("/") + "/" + name] = f
    return out


def pin_misfits(lock_models, by_path):
    """Join each full-lock entry to the manifest by its install path and compare the pin the entry's source form carries.

    `fetch check` verifies install paths and that a hash exists, not that the URL
    is at the manifest's commit or names the manifest's file, so this does.
    """
    out = []
    seen = set()
    for e in lock_models:
        path = e["paths"][0]["path"]
        f = by_path.get(path)
        if f is None:
            out.append((path, "no manifest entry"))
            continue
        seen.add(path)
        source, file = f["source"], f["file"]
        if source.startswith("hf:"):
            m = re.fullmatch(r"https://huggingface\.co/([^/]+/[^/]+)/resolve/([0-9a-f]{40})/(.*)", e["url"])
            pin = f.get("revision", "")
            ok = bool(m) and m.group(1) == source[3:] and m.group(3) == file
            if "x-origin" in f:
                ok = ok and m.group(2) == pin and bool(re.fullmatch("[0-9a-f]{40}", pin))
            elif re.fullmatch("[0-9a-f]{40}", pin):
                ok = ok and m.group(2) == pin
        elif source.startswith("gh:"):
            repo, _, tag = source[3:].rpartition("@")
            ok = e["url"] == f"https://github.com/{repo}/releases/download/{tag}/{file}"
            if f.get("sha256"):
                ok = ok and e["hashes"][0]["hash"] == f["sha256"]
        else:
            ok = False
        if not ok:
            out.append((path, "url does not carry the manifest's source, file and pin"))
    out += [(p, "no lock entry") for p in sorted(set(by_path) - seen)]
    return out


def test_every_full_lock_entry_carries_the_manifests_source_file_and_pin_for_its_install_path():
    assert pin_misfits(yml("comfy-lock.yaml")["models"], manifest_files_by_path()) == []


def test_the_pin_check_rejects_a_stale_pin_and_a_substitution_between_approved_sources():
    by_path = manifest_files_by_path()
    models = copy.deepcopy(yml("comfy-lock.yaml")["models"])
    hf = [e for e in models if "huggingface.co" in e["url"]]
    a, b = hf[0], hf[1]
    a["url"], b["url"] = b["url"], a["url"]  # both URLs are approved, each at the other's path
    swapped = {e["paths"][0]["path"] for e in (a, b)}
    assert {p for p, _ in pin_misfits(models, by_path)} == swapped
    # a native entry that loses its pin no longer accepts whichever commit the lock holds
    unpinned = copy.deepcopy(by_path)
    native = next(p for p, f in unpinned.items() if "x-origin" in f and f["source"].startswith("hf:"))
    for lost in ({"revision": "main"}, None):
        unpinned[native] = dict(unpinned[native])
        unpinned[native].pop("revision", None)
        if lost:
            unpinned[native].update(lost)
        assert [p for p, _ in pin_misfits(yml("comfy-lock.yaml")["models"], unpinned)] == [native]
    stale = copy.deepcopy(yml("comfy-lock.yaml")["models"])
    stale[0]["url"] = re.sub(r"/resolve/[0-9a-f]{40}/", "/resolve/" + "0" * 40 + "/", stale[0]["url"])
    assert [p for p, _ in pin_misfits(stale, by_path)] == [stale[0]["paths"][0]["path"]]


def lock_paths(profile):
    return {e["model"]: {p["path"] for p in e["paths"]} for e in yml(f"locks/{profile}.yaml")["models"]}


def loader_misfits(loaders, exceptions, locks):
    """(template, file) pairs whose lock does not install the file at models/<folder>/<file>, for each folder its loader reads.

    `locks` maps a template to the {file: paths} of the lock that must install it.
    """
    out = []
    for template, names in loaders.items():
        if template not in locks:
            continue
        for name, folders in names.items():
            want = {f"models/{folder}/{name}" for folder in folders}
            have = locks[template].get(name, set())
            # The exception names the exact paths the lock installs, so only the disclosed difference passes.
            allowed = exceptions.get(template, {}).get("names", {}).get(name)
            if allowed is not None:
                if have != set(allowed):
                    out.append((template, name))
            elif not want <= have:
                out.append((template, name))
    return out


def locks_by_template():
    caps = yml("models/capabilities.yaml")
    out = {}
    for template, cap in WORKFLOWS["workflows"].items():
        merged = {}
        for profile in caps[cap]["profiles"]:
            for name, paths in lock_paths(profile).items():
                merged.setdefault(name, set()).update(paths)
        out[template] = merged
    # An outside template has no complete set; its published files are checked in the full lock.
    full = {}
    for name, paths in {e["model"]: {p["path"] for p in e["paths"]} for e in yml("comfy-lock.yaml")["models"]}.items():
        full[name] = paths
    for template in WORKFLOWS["outside"]:
        out[template] = full
    return out


def test_every_loader_input_is_installed_by_the_selected_lock_at_the_folder_the_pinned_template_reads():
    assert loader_misfits(TAGS["loaders"], TAGS["directory_exceptions"], locks_by_template()) == []


def _fixture_covers(loaders):
    want = {t: set() for t in list(WORKFLOWS["workflows"]) + list(WORKFLOWS["outside"])}
    for f in files():
        name = f.get("as") or f["file"].rsplit("/", 1)[-1]
        for t in (f.get("x-origin") or {}).get("templates", []):
            want[t].add(name)
    return all(names <= set(loaders.get(template, {})) for template, names in want.items()) and set(loaders) <= set(want)


def test_the_loader_fixture_names_every_published_file_each_template_loads():
    # A dropped fixture row would otherwise drop its coverage.
    assert _fixture_covers(TAGS["loaders"])


def test_the_only_folder_exception_is_the_disclosed_one():
    assert TAGS["directory_exceptions"] == {"flux_depth_lora_example": {
        "names": {"flux1-dev-fp8.safetensors": ["models/checkpoints/flux1-dev-fp8.safetensors"]}, "reason": TAGS["directory_exceptions"]["flux_depth_lora_example"]["reason"]}}
    assert TAGS["loaders"]["flux_depth_lora_example"]["flux1-dev-fp8.safetensors"] == ["diffusion_models"]
    assert "flux1-dev-fp8.safetensors" in DOC


def test_the_loader_check_rejects_a_file_installed_in_the_wrong_folder_and_a_lost_loader_row():
    locks = locks_by_template()
    template = "image_qwen_image_2_1_t2i"
    name = next(n for n, v in TAGS["loaders"][template].items() if v == ["vae"] and n in locks[template])
    moved = copy.deepcopy(locks)
    moved[template][name] = {f"models/checkpoints/{name}"}
    assert loader_misfits(TAGS["loaders"], TAGS["directory_exceptions"], moved) == [(template, name)]
    # the lock lacks the file altogether
    gone = copy.deepcopy(locks)
    del gone[template][name]
    assert (template, name) in loader_misfits(TAGS["loaders"], TAGS["directory_exceptions"], gone)
    # the exception is limited to its own template and file
    other = copy.deepcopy(locks)
    other["flux1_dev_uso_reference_image_gen"]["flux1-dev-fp8.safetensors"] = {"models/diffusion_models/flux1-dev-fp8.safetensors"}
    assert loader_misfits(TAGS["loaders"], TAGS["directory_exceptions"], other) == [("flux1_dev_uso_reference_image_gen", "flux1-dev-fp8.safetensors")]
    # the exception covers only the disclosed path: any other install of the pair fails
    depth = "flux_depth_lora_example"
    for paths in ({"models/loras/flux1-dev-fp8.safetensors"},
                  {"models/checkpoints/flux1-dev-fp8.safetensors", "models/loras/flux1-dev-fp8.safetensors"},
                  set()):
        broken = copy.deepcopy(locks)
        broken[depth]["flux1-dev-fp8.safetensors"] = paths
        assert loader_misfits(TAGS["loaders"], TAGS["directory_exceptions"], broken) == [(depth, "flux1-dev-fp8.safetensors")]


def test_a_lost_fixture_row_fails_the_coverage_check():
    template = "image_qwen_image_2_1_t2i"
    loaders = copy.deepcopy(TAGS["loaders"])
    name = next(iter(loaders[template]))
    del loaders[template][name]
    assert not _fixture_covers(loaders)
