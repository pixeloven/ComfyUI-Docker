# The model catalog

The `comfyctl` image carries a model catalog at `/catalog/`: the default set the
examples use, and references to the models that ComfyUI's official workflow
templates load. It publishes **references only**: a source, a pinned revision,
a file name, a size and a hash. No weights are in this repository or in an
image. `fetch` downloads them from the host when you ask.

## What is in it

- **The default set.** Four profiles, `preview`, `image`, `image-fast` and
  `everything`, built from the groups `preview-decoders`, `qwen-image`,
  `qwen-image-text-encoder`, `qwen-image-vae`, `qwen-image-lightning` and
  `real-esrgan`. Their names and the files each downloads change only
  in a major version (`VERSIONING.md` → *The model catalog*).
- **Official-template models.** 150 files that Comfy's own workflow templates
  load, grouped by model family. Each carries `x-origin.kind: native`, the
  template ids that load it and, where Comfy publishes one, the tutorial page
  (`x-origin.tutorials`). Other models are not published here.
- **One definition per file.** A file that is both in the default set and an
  official-template model is defined once, in the default set's group
  (`models/starter/default.yaml`), with its `x-origin`.
- **Three exceptions, all in the default set.** `RealESRGAN_x4plus.pth` and the
  two TAESD preview decoders are not official-template models, so they carry no
  `x-origin`. Nothing else may. The four default-set files that are
  official-template models keep the lock labels (`diffusion_model`,
  `text_encoder`, `lora`) the default profiles always had, so a capability that
  uses them requires those labels, not the plural folder names the other groups use.

```sh
comfyctl fetch fetch /catalog/locks/preview.yaml /app --apply        # the default preview set
comfyctl fetch fetch /catalog/locks/wan22-5b.yaml /app --apply       # one model family profile
comfyctl fetch fetch /catalog/comfy-lock.yaml /app --apply           # every file, about 1.2 TB
```

Pick a profile from `models/profiles.yaml`, or a workflow from
`models/capabilities.yaml`, which lists the profiles each one needs.

## Layout

| Path | What it is |
|---|---|
| `models/<family>/<lineage>.yaml` | One file per lineage: groups of files, a `summary` and an `x-license` per group. This is the source you edit. |
| `models/starter/default.yaml` | The default set's groups |
| `models/profiles.yaml`, `models/capabilities.yaml`, `models/_meta.yaml` | Profiles, capabilities, and the manifest's name and `auth` map |
| `comfy.yaml` | The manifest, generated from `models/` with `comfyctl fetch build` |
| `comfy-lock.yaml`, `locks/<profile>.yaml` | The resolution: exact URLs and sha256 hashes, one lock per profile |
| `tests/catalog/` | The publish gate, its tests, `groups.allowlist` and `sources.allowlist` |

Files and groups are laid out by model family, so a family's files, license and
summary sit together. The workflow view lives in the capability names and in
each file's `x-origin.templates` and `x-origin.tutorials`, not in folders.

## Fields

| Field | On | Meaning |
|---|---|---|
| `x-origin.kind` | a file | Always `native` for a published official-template reference |
| `x-origin.templates` | a file | Ids of the official Comfy templates that load it |
| `x-origin.tutorials` | a file | Their tutorial pages on docs.comfy.org, sorted and de-duplicated; absent when Comfy publishes none, which is the case for many files, so do not expect one |
| `x-bytes` | a file | The file's size in bytes |
| `x-variant` | a file | The model it is a variant of and its precision |
| `x-license` | a group | One entry per upstream repository: `id` as the model card gives it, `name` where the card says `other`, and `source`, the card's address. `id: unknown` flags a card that states no licence; the catalog does not guess one |

A licence in `x-license` is what the upstream card says, not legal advice, and
several are non-commercial or community licences. Read the card before you use
or redistribute what you fetch.

## Capability names

Each capability is named `<media>-<task>-<family>[-<variant>]`, so a name says
what it does before which model it is. `<media>` is `image`, `video`, `audio`,
`3d` or `utility`, as in Comfy's template ids. `<task>` is one word from this
table, taken from Comfy's template tags. A task word is added here in the same
change that first uses it, and `tests/catalog/test_catalog.py` fails a capability
whose media or task is not listed, and a listed word nothing uses.

| Task | Comfy template tag | Media |
|---|---|---|
| `t2i` | Text to Image | image |
| `edit` | Image Edit, Video Edit | image, video |
| `control` | ControlNet | image, video |
| `t2v` | Text to Video | video |
| `i2v` | Image to Video | video |
| `flf2v` | FLF2V | video |
| `a2v` | Audio to Video | video |
| `lipsync` | Lip Sync | video |
| `animate` | Character Replacement | video |
| `motion` | Motion Control | video |
| `i23d` | Image to 3D | 3d |
| `upscale` | Image Upscale, Video Upscale | utility |
| `interpolate` | Frame Interpolation | utility |
| `inpaint` | Inpainting, Outpainting | utility |
| `prompt` | LLM, Text Generation | utility |
| `depth` | Depth | utility |
| `segment` | Segmentation, Element Segmentation, Remove Background | utility |
| `pose` | Pose Map | utility |
| `normal` | Normal Estimation | utility |
| `albedo` | Albedo Estimation | utility |
| `geometry` | Depth Estimation, Normal Estimation | utility |
| `generate` | No single tag: one entry serves several modes that Comfy tags separately | video |

A capability is one existing entry, so its name carries its task, not every mode
it can run. Where an entry serves several modes with no single Comfy tag it takes
`generate`. The modes of each:

| Capability | Modes the same files serve |
|---|---|
| `video-generate-ltx23-dev-fp8-distill-1-1` | text to video, image to video and image-plus-audio video |
| `video-generate-wan22`, `video-generate-wan22-5b` | text to video and image to video; the Wan 2.2 14B first/last-frame workflow installs through `video-i2v-wan22-14b-fp8`, which holds the two 4-step LoRAs it loads |
| `video-generate-wan22-conditioned` | audio-driven, control-video, camera-path and character motion transfer |
| `video-generate-minimax-h3-fl2va-int8` | the int8 FL2VA checkpoint: text to video, image to video, and continuing a clip |
| `video-generate-minimax-h3-ref2va-int8` | the int8 Ref2VA checkpoint: reference-to-video and multi-frame reference |
| `video-generate-minimax-h3-fast-int8` | the eight-step distilled FL2VA (first/last-frame video with audio) checkpoint; its templates are tagged both Text to Video and Image to Video, so it serves both |

A capability's profile is the install set for the workflows it names. Two
things to know about the sets, because a group is the unit a profile can add:

- The default set's Qwen-Image files are three groups, `qwen-image` (the 2512
  checkpoint), `qwen-image-text-encoder` and `qwen-image-vae`, so a Qwen,
  Krea 2 or Anima profile that needs only the encoder or VAE does not fetch the
  20.4 GB checkpoint. `image` and `image-fast` list all three and download exactly
  what they always did.
- The two MiniMax H3 int8 capabilities have a profile each, sharing the text
  encoder and both VAEs, so each fetches only its own checkpoint and adapter.
- FLUX.1 Kontext and FLUX.1 Fill are separate groups, `flux1-kontext-model` and
  `flux1-fill-model`: `flux1-edit` fetches Kontext, `flux1-fill` fetches Fill, and
  neither needs the other's checkpoint (Fill is a gated 23.8 GB download).

Some official templates also load files that are not in this catalog, because
they are not official-template models. The catalog installs the files it has and
does not add the rest, so the workflow needs them from you:

| Workflow | Files it loads that are not in the catalog |
|---|---|
| `image-edit-qwen` (template `image_qwen_image_edit`) | `Qwen-Image-Edit-Lightning-4steps-V1.0-bf16.safetensors` |
| `image-control-flux1` (template `flux_depth_lora_example`) | `lotus-depth-d-v1-1.safetensors`, `vae-ft-mse-840000-ema-pruned.safetensors`; and `flux1-dev-fp8.safetensors` is installed under `models/checkpoints/`, but this template loads it from `models/diffusion_models/`, so put it there too |
| `image-control-qwen` (template `image_qwen_image_instantx_controlnet`) | `lotus-depth-d-v1-1.safetensors`, `vae-ft-mse-840000-ema-pruned.safetensors` (both InstantX control weights are installed) |
| the three templates that load `RealESRGAN_x4plus.safetensors` | the default set installs that upscaler as `RealESRGAN_x4plus.pth`, a different file name |

A published capability describes only published files. A model that is not in
this catalog is not part of a capability that carries its name, so a profile
here can be a subset of the same-named profile elsewhere.

## Changing the catalog

1. Edit `models/<family>/<lineage>.yaml`. A new group also goes in
   `tests/catalog/groups.allowlist`, and a new repository in
   `tests/catalog/sources.allowlist`, in the same change, so adding either is
   always a reviewed edit. A new profile gets a lock in step 3, and a capability
   names it; add profiles only for sets a capability uses, since a published
   profile name is held to the major-version rule.
2. Rebuild the manifest: `comfyctl fetch build models/ -O comfy.yaml --header models/header.txt`.
3. Update the locks, by what changed:
   - **A group, profile or capability changed, no file added.** Offline: derive
     each profile's lock from the full one, with
     `comfyctl fetch resolve comfy.yaml --profile <name> --from-lock comfy-lock.yaml -O locks/<name>.yaml`.
   - **A file added, or a pin moved (`revision:` or a hash).** Give the file its
     `revision:` (a commit, so the lock pins the exact revision) and its `x-bytes`,
     which `resolve` does not report: read the size from the host's file listing.
     `resolve` writes no lock unless every source in the manifest resolves, so do
     not point it at the whole manifest unless you can reach every file. Instead:
     1. Build a scratch manifest holding only the changed groups (copy `comfy.yaml`'s
        `name`, `auth` and those entries of `models:`, with empty `profiles:` and
        `capabilities:`) and resolve it:
        `comfyctl fetch resolve scratch.yaml -O scratch-lock.yaml`.
     2. In `comfy-lock.yaml`, keep an entry only if its file's source and exact
        `revision:` are unchanged, replace the entries of files whose pin moved with
        the scratch lock's, and add the new ones. `resolve` writes entries ordered
        by install path, so keep that order. A trusted entry from an older lock
        may stand in for one you cannot resolve only for the same source and the
        same commit; say so in the change. The header (`models/lock-header.txt`)
        stays.
     3. Compare the pins before anything else is derived: `comfyctl fetch check
        comfy.yaml comfy-lock.yaml` checks install paths and that each entry has a
        hash, but not that an entry's URL is at the manifest's commit, so it passes a
        stale entry for the same path. `pytest tests/catalog` joins each entry of the
        full lock to the manifest by install path and fails one whose URL is not the
        manifest's source, file and pin (a Hugging Face repository and commit, or a
        GitHub release tag, asset and stated `sha256:`); profile locks are covered by
        `fetch check --parent`, which requires them to be verbatim subsets of it. Both must pass, and the diff of
        `comfy-lock.yaml` should show only your files.
     What `resolve` reads: for a Hugging Face file the host serves through its
     large-file store, one `HEAD` request that returns the sha256 and the commit;
     for any other file one streamed download of the whole body to hash it. For a
     GitHub release asset it reads the release API: an asset that lists a `digest`
     there needs no download, and one that does not (older uploads) is streamed
     unless the manifest entry states its `sha256:`. A gated repository needs
     `HF_TOKEN` for an account that has accepted its terms. `resolve` follows only
     the first hop, so a repository renamed upstream is reported as gated even with
     the token set: point the entry at the new name, or keep the trusted entry from
     the existing lock in step 2 and say so in the change. The host's public file
     listing confirms a gated file's size but masks its hash, so never guess one.
   - **After either change,** derive the lock of every profile that contains an
     affected group from the full lock, as in the first bullet. The full lock is the
     source of truth: `fetch check --parent` fails a profile lock that differs from it.
4. Run the gate: `make catalog-gate`, and `cd services && uv run --locked pytest -q`.

CI runs the same checks. A model added to a profile is a minor change, and a
profile or file removed or renamed is major.

## The publish gate

`tests/catalog/gate.py` fails a change that lets anything outside the published
scope into `models/`, `comfy.yaml`, `comfy-lock.yaml` or `locks/`:

- an entry whose `x-origin.kind` is not `native`, a Civitai source, an `nsfw`
  mention, a `*.facts.yaml` sidecar, or any file in those places that is not
  a source file, the manifest, its lock or one lock per profile;
- a source, card link or lock URL naming a repository that is not on
  `tests/catalog/sources.allowlist`: the repository, not only the host, because a
  private repository sits on the same host as a public one;
- a host, path, budget or cache wording; a group missing from the allowlist; a
  group without an `x-license`; a lock without a profile or the reverse.

It checks the file text and the decoded YAML, so a source, a link or a word
written with a YAML escape or in a quoted form is found too, and only a documentation
link itself is exempt, not the words around it. Valid YAML of the wrong shape (a
`groups` that is not a list, a file entry that is not a mapping) is reported by
position, not left to fail. A message names a file by its path only where the format
fixes the name (`comfy.yaml`, `models/profiles.yaml`) and otherwise by position
(`models/ file #5`; `python tests/catalog/gate.py --files` lists them, for a local
run). It gives the rule with a line or a position (`group #2`, `<key #5>`), never the
rejected value, a profile name or a parser message, so a public log does not repeat
what the gate exists to keep out. The catalog tests run the gate first and stop
with its messages if it fails, so a test that prints the values it compares cannot
print a value the gate refused. `make catalog-gate`
(`tests/catalog/check.sh`, also what CI runs) adds three checks: `comfy.yaml` is
what `fetch build` makes of `models/`; `comfyctl fetch check` passes over a copy
holding only the published files, which is also what refuses a profile or
capability that names something the tree does not publish; and gitleaks finds no
secret in that copy.
