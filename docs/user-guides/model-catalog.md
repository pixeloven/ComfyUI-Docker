# The model catalog

The `comfyctl` image carries a model catalog at `/catalog/`: the default set the
examples use, and references to the models that ComfyUI's official workflow
templates load. It publishes **references only**: a source, a pinned revision,
a file name, a size and a hash. No weights are in this repository or in an
image. `fetch` downloads them from the host when you ask.

## What is in it

- **The default set.** Four profiles, `preview`, `image`, `image-fast` and
  `everything`, built from the groups `preview-decoders`, `qwen-image`,
  `qwen-image-lightning` and `real-esrgan`. Their names and members change only
  in a major version (`VERSIONING.md` → *The model catalog*).
- **Official-template models.** 150 files that Comfy's own workflow templates
  load, grouped by model family. Each carries `x-origin.kind: native`, the
  template ids that load it and, where Comfy publishes one, the tutorial page
  (`x-origin.tutorials`). Other models are not published here.
- **One definition per file.** A file that is both in the default set and an
  official-template model is defined once, in the default set's group
  (`models/starter/default.yaml`), with its `x-origin`.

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
| `models/starter/default.yaml` | The default set's four groups |
| `models/profiles.yaml`, `models/capabilities.yaml`, `models/_meta.yaml` | Profiles, capabilities, and the manifest's name and `auth` map |
| `comfy.yaml` | The manifest, generated from `models/` with `comfyctl fetch build` |
| `comfy-lock.yaml`, `locks/<profile>.yaml` | The resolution: exact URLs and sha256 hashes, one lock per profile |
| `tests/catalog/` | The publish gate, its tests and `groups.allowlist` |

Files and groups are laid out by model family, so a family's files, license and
summary sit together. The workflow view lives in the capability names and in
each file's `x-origin.templates` and `x-origin.tutorials`, not in folders.

## Fields

| Field | On | Meaning |
|---|---|---|
| `x-origin.kind` | a file | Always `native` for a published official-template reference |
| `x-origin.templates` | a file | Ids of the official Comfy templates that load it |
| `x-origin.tutorials` | a file | Their tutorial pages on docs.comfy.org, sorted and de-duplicated; absent when Comfy publishes none |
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
| `normal` | Normal Estimation | utility |
| `albedo` | Albedo Estimation | utility |
| `generate` | No single tag: one entry serves several modes that Comfy tags separately | video |

A capability is one existing entry, so its name carries its task, not every mode
it can run. Where an entry serves several modes with no single Comfy tag it takes
`generate`. The modes of each:

| Capability | Modes the same files serve |
|---|---|
| `video-generate-ltx23-dev-fp8-distill-1-1` | text to video, image to video and image-plus-audio video |
| `video-generate-wan22`, `video-generate-wan22-5b` | text to video, image to video and first/last frame |
| `video-generate-wan22-conditioned` | audio-driven, control-video, camera-path and character motion transfer |
| `video-generate-minimax-h3-fast-int8` | the eight-step distilled FL2VA (first/last-frame video with audio) checkpoint; its templates are tagged both Text to Video and Image to Video, so it serves both |

A published capability describes only published files. A model that is not in
this catalog is not part of a capability that carries its name, so a profile
here can be a subset of the same-named profile elsewhere.

## Changing the catalog

1. Edit `models/<family>/<lineage>.yaml`. A new group also goes in
   `tests/catalog/groups.allowlist`, in the same change, so adding one is always
   a reviewed edit.
2. Rebuild the manifest: `comfyctl fetch build models/ -O comfy.yaml --header models/header.txt`.
3. Resolve and derive the locks: `comfyctl fetch resolve comfy.yaml -O comfy-lock.yaml --header models/lock-header.txt`
   (network; reads headers only, downloads no weights), then
   `comfyctl fetch resolve comfy.yaml --profile <name> --from-lock comfy-lock.yaml -O locks/<name>.yaml`
   for each profile that changed.
4. Run the gate: `make catalog-gate`.

CI runs the same checks. A model added to a profile is a minor change, and a
profile or file removed or renamed is major.

## The publish gate

`tests/catalog/gate.py` fails a change that lets anything outside the published
scope into `models/`, `comfy.yaml`, `comfy-lock.yaml` or `locks/`: an entry whose
`x-origin.kind` is not `native`, a Civitai source, an `nsfw` mention, a
`*.facts.yaml` sidecar, a link outside the public hosts it lists, a host, path,
budget or cache wording, a group missing from the allowlist, a profile naming a
group the tree does not publish, and a group without an `x-license`. CI also runs
gitleaks over the tree and `comfyctl fetch check` over a copy that holds only the
published files.
