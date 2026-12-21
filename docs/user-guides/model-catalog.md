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
| `inpaint` | Inpainting | utility |
| `prompt` | LLM | utility |
| `depth` | Depth | utility |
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
| `video-generate-wan22`, `video-generate-wan22-5b` | text to video, image to video and first/last frame |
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

Some official templates also load files that are not in this catalog, because
they are not official-template models. The catalog installs the files it has and
does not add the rest, so the workflow needs them from you:

| Workflow | Files it loads that are not in the catalog |
|---|---|
| `image-edit-qwen` (template `image_qwen_image_edit`) | `Qwen-Image-Edit-Lightning-4steps-V1.0-bf16.safetensors` |
| `image-control-flux1` (template `flux_depth_lora_example`) | `lotus-depth-d-v1-1.safetensors`, `vae-ft-mse-840000-ema-pruned.safetensors` |
| `image-control-qwen` (template `image_qwen_image_instantx_controlnet`) | `Qwen-Image-InstantX-ControlNet-Union.safetensors`, `lotus-depth-d-v1-1.safetensors`, `vae-ft-mse-840000-ema-pruned.safetensors` |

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
   - **A file added.** Give the file its `revision:` (a commit, so the lock
     pins the exact revision) and its `x-bytes`, which `resolve` does not report:
     read the size from the host's file listing. Then update the full lock:
     `comfyctl fetch resolve comfy.yaml -O comfy-lock.yaml --header models/lock-header.txt`.
     It re-resolves every file. For a file the host serves through its large-file
     store that is one `HEAD` request that returns the sha256 and the commit; for
     any other file, and for a GitHub asset with no `sha256:` in the manifest, it
     streams the whole body to hash it. It needs `HF_TOKEN` for a gated
     repository, and it follows only the first hop, so a repository renamed
     upstream is reported as gated even with the token set. With every revision
     pinned, the diff of `comfy-lock.yaml` should show only your new entry; any
     other change is a moved pin to look into. For a renamed repository or a
     gated file you cannot reach, carry the hash from a lock you already trust
     and say so in the change: the host's public file listing confirms a gated
     file's size but masks its hash. Do not guess one. Then derive the lock of
     every profile that contains the file, as above.
   - **A pin moved (`revision:` or a hash).** Re-resolve the file, then re-derive
     the profile locks that contain it from the new full lock. The parent lock is
     the source of truth: `fetch check --parent` fails a profile lock that differs
     from it.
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

Its messages name the file, the line and the rule, never the rejected value, so a
public log does not repeat what the gate exists to keep out. `make catalog-gate`
(`tests/catalog/check.sh`, also what CI runs) adds three checks: `comfy.yaml` is
what `fetch build` makes of `models/`; `comfyctl fetch check` passes over a copy
holding only the published files, which is also what refuses a profile or
capability that names something the tree does not publish; and gitleaks finds no
secret in that copy.
