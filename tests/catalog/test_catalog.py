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

# The default set as published before the catalog grew (comfy.yaml at 6.2.0).
STARTER_PROFILES = {
    "preview": ["preview-decoders"],
    "image": ["qwen-image", "real-esrgan"],
    "image-fast": ["qwen-image", "qwen-image-lightning", "real-esrgan"],
    "everything": ["image-fast"],
}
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


def test_starter_profiles_keep_their_members():
    profiles = yml("models/profiles.yaml")
    assert {n: profiles[n] for n in STARTER_PROFILES} == STARTER_PROFILES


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


# A workflow is installed by its capability's profile: each row is an official
# template, the capability that names it, and files it loads that the profile's
# lock must hold. The rows are the workflows whose files used to sit outside
# every profile, plus the Qwen edit one that pointed at the wrong checkpoint.
WORKFLOWS = [
    ("image_qwen_image_edit", "image-edit-qwen",
     {"qwen_image_edit_fp8_e4m3fn.safetensors", "qwen_2.5_vl_7b_fp8_scaled.safetensors", "qwen_image_vae.safetensors"}),
    ("flux_depth_lora_example", "image-control-flux1",
     {"flux1-depth-dev-lora.safetensors", "flux1-dev-fp8.safetensors", "t5xxl_fp16.safetensors", "ae.safetensors"}),
    ("video_minimax_h3_t2v", "video-generate-minimax-h3-fl2va-int8",
     {"minimax_h3_fl2va_pruned_int8_convrot.safetensors", "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors",
      "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax_h3_video_vae_int8_convrot.safetensors",
      "minimax_h3_audio_vae_fp32.safetensors"}),
    ("video_minimax_h3_r2v", "video-generate-minimax-h3-ref2va-int8",
     {"minimax_h3_ref2va_pruned_int8_convrot.safetensors", "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors",
      "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax_h3_video_vae_int8_convrot.safetensors",
      "minimax_h3_audio_vae_fp32.safetensors"}),
    ("utility_depth_anything3_image_depth_estimation", "utility-depth-anything3",
     {"depth_anything_3_mono_large.safetensors"}),
    ("utility_moge3_geometry_estimation", "utility-geometry-moge3", {"moge_3_vitg_fp16.safetensors"}),
    ("utility_sdpose_multi_person", "utility-pose-sdpose",
     {"sdpose_wholebody_fp16.safetensors", "rt_detr_v4-x-hgnet_fp16.safetensors"}),
    ("utility_sam3d_body", "utility-pose-sam3d-body",
     {"sam_3d_body_dinov3_bf16.safetensors", "rt_detr_v4-x-hgnet_fp32.safetensors", "sam3.1_multiplex_fp16.safetensors"}),
]


def native_files_loaded_by(template):
    return {f["file"].rsplit("/", 1)[-1] for f in files()
            if template in (f.get("x-origin") or {}).get("templates", [])}


def test_each_named_workflow_installs_the_files_it_loads():
    caps = yml("models/capabilities.yaml")
    for template, cap, expected in WORKFLOWS:
        assert expected <= native_files_loaded_by(template), template
        fetched = set().union(*(lock_names(p) for p in caps[cap]["profiles"]))
        assert expected <= fetched, (template, expected - fetched)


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
