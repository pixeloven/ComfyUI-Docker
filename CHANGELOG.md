# Changelog

Everything this repo publishes, under one version: the ComfyUI images
(`complete`, `core`, `runtime`), the `mcp` and `mcp-convert` images, the `comfyctl` image **and the
`comfyctl` wheel**, and the skills plugin. Released as `vX.Y.Z`; the version lives in
`VERSION`, and every manifest that states it must agree. Up to 5.x the `comfyctl` image was
the `fetch` image, and a release also shipped a `comfyfetch` wheel.

This is **our packaging version**, not what is inside the image. `COMFYUI_VERSION`
is pinned in `docker-bake.hcl`, published alongside, and moves independently —
see `VERSIONING.md`.

## Unreleased

### Changed

- **The Compose examples now publish ComfyUI on `127.0.0.1` only.** Up to 6.3.0
  all five published port 8188 on every interface, and ComfyUI has no sign-in.
  **If you reach an example from another device, set
  `COMFY_BIND_ADDRESS=0.0.0.0` in its `.env`** and run `docker compose up -d`
  again. `0.0.0.0` is IPv4 only. `COMFY_PORT` works as before, and the images,
  the Helm chart and the Kubernetes examples are unchanged.

## 6.3.0 — 2026-12-21

### Added

- **The model catalog now lists the 150 models ComfyUI's official workflow
  templates load.** The `comfyctl` image's `/catalog/` gains references to them
  (source, pinned revision, file, size, sha256; never the weights): 77 profiles
  beside the four starter ones, each one install set a workflow needs, such as `flux1` or
  `wan22-5b`, and 73 capabilities named `<media>-<task>-<family>[-<variant>]` that say what a workflow
  needs. Each file carries the templates that load it, and the tutorial page
  where Comfy publishes one. Each
  group carries an `x-license` copied from its upstream model card, and one
  group whose card states no licence (`flux2-loras`) is flagged `unknown`, not
  guessed. A minor change: models and profiles added, none removed. The four
  starter profiles keep their names.
  The source is now `models/<family>/<lineage>.yaml`, built into `comfy.yaml` with
  `comfyctl fetch build`, and `docs/user-guides/model-catalog.md` describes it.
  The starter profiles download the same files as before, with one change: the
  default set's Lightning LoRA is now pinned to the revision that `main` pointed
  at instead of following `main`. The root `comfy.yaml` and `comfy-lock.yaml`
  gain the 150 references, and each new profile has its own lock under `locks/`. Every one of
  the 150 files is in a profile a capability names, so none is reachable only
  through the full lock. The default set's Qwen files are now three groups
  (`qwen-image`, `qwen-image-text-encoder`, `qwen-image-vae`), so the other Qwen,
  Krea 2 and Anima profiles skip the 20.4 GB checkpoint they do not load; `image`
  and `image-fast` download exactly what they did. FLUX.1 Fill and Kontext, and the two
  MiniMax H3 int8 checkpoints, have their own profiles, so a workflow fetches only its own weights. The full lock, `comfy-lock.yaml`, is about 1.2 TB.
- **A publish gate for the catalog (`make catalog-gate`, CI's `validate-models`).**
  It fails a change that adds anything but an official-template reference,
  a Civitai source, a repository not on an approved list (checked on the decoded YAML as well as the text), a group missing
  from `tests/catalog/groups.allowlist`, a profile that names a group the
  tree does not publish, or a secret (gitleaks), and it runs `fetch check`
  over the published files alone.
- **A Helm chart, `charts/comfyui` (#52).** `helm install comfyui
  oci://ghcr.io/pixeloven/charts/comfyui --version X.Y.Z` deploys the same
  ComfyUI as `examples/kubernetes/`: a `Recreate` Deployment running as UID/GID
  1000 with `fsGroup`, seven claims (each can use an `existingClaim`, or an
  `emptyDir` when disabled), a Service, and an optional Ingress. Values cover the
  image, `env`, resources, placement (`nodeSelector`, `tolerations`, `affinity`,
  `runtimeClassName`), the grace period, `extraModelPaths` (written to
  `/app/extra_model_paths.yaml`) and extra volumes. The model fetch is opt-in:
  `models.enabled` adds an init container that fetches a catalog profile
  (`models.profile`, default `preview`) from the `comfyctl` image, or a lock you
  supply in `models.lock`, with `HF_TOKEN` and `CIVITAI_TOKEN` from an optional
  Secret. It is off by default because every pod start re-hashes the whole
  lock, about 30 GB for the `image` profiles. The chart's `version` and
  `appVersion` are this repository's version, checked with the other version
  files on every push, and its images default to that version's tags. A release
  pushes it to GHCR; `make validate` and CI lint it and check what it renders
  with kubeconform. A chart value removed or renamed is a major change
  (`VERSIONING.md`).

- **The `comfyctl` image carries the model catalog at `/catalog/`.**
  `comfy.yaml`, `comfy-lock.yaml` and one lock per profile under `locks/`
  (`preview`, and now `image`, `image-fast` and `everything`, each derived
  offline from `comfy-lock.yaml`), so a profile fetches from plain Docker or
  Kubernetes with no clone: `<image> fetch fetch /catalog/locks/<profile>.yaml
  /app --apply`. The image build fails unless `fetch check` passes on the
  manifest, the full lock and every profile lock. The catalog rides this one
  release line: a re-pin is a patch, an added model or profile a minor, and a
  profile removed or renamed, or a model removed from one, is major
  (`VERSIONING.md` → *The model catalog*). `examples/kubernetes/with-models/` is
  an opt-in patch that adds an init container fetching the `preview` profile
  into the models volume on every pod start, with `HF_TOKEN` and
  `CIVITAI_TOKEN` from an optional Secret; `make validate` and CI validate the
  Deployment it makes. The Compose examples' `COMFY_LOCK` default is
  unchanged. The root catalog files gain the new references and locks; the
  starter downloads they pin are preserved. Additive, so a minor change.

- **The image as a runtime for developing a node pack (#180).** The runtime
  contract has a new section, *Developing a Node Pack*: mounting a pack's
  source at `/app/custom_nodes/<pack>` (the entrypoint's `chown` stops at the
  volume roots, so the source keeps its owner under any `PUID` or UID),
  installing its requirements into the node venv, what each kind of change
  needs to load (Python always needs a restart; JavaScript in a web directory
  ComfyUI already serves is reloaded from disk), restarting through Manager's
  reboot route or `docker restart`, and where import errors appear.
  `examples/core-cpu/docker-compose.dev-pack.yml` is a Compose override that
  mounts a pack into the CPU example, and `make validate` resolves it.
  `tests/smoke/run.sh` (`make smoke`, CI's `smoke-cpu`) now mounts a one-node
  fixture pack that way, from a source owned by another UID, and fails unless
  its class is in `/object_info` and the source keeps its owner. A change under
  `tests/smoke/` now runs `smoke-cpu` on a pull request.

- **Every image says which build of this repo it is (#89).** `complete`,
  `core`, `runtime`, `mcp`, `mcp-convert` and `comfyctl` carry
  `io.github.pixeloven.comfyui-docker.version` (`X.Y.Z` from a release tag,
  the commit's `<sha8>` from `main`, `nightly` from the nightly) and
  `org.opencontainers.image.revision` (the full commit), so a digest pinned
  downstream can be checked against the release it came from with
  `docker buildx imagetools inspect`, without a pull. `VERSIONING.md` →
  *Pin by digest anyway* has the one-liner. `org.opencontainers.image.version`
  still states the ComfyUI inside. Additive, so a minor change.

### Changed

- **`COMFY_ENABLE_MANAGER`, `COMFY_ENABLE_ASSETS` and `COMFY_ENABLE_NODE_VENV`
  accept `true`, `1` or `yes` in any case** (#117). Only the exact string
  `true` turned them on, so `TRUE`, `1` or `yes` silently turned the feature
  off. Any other value still turns it off. Additive, so a minor change.

- **`IMAGE-DIGESTS.txt` names each digest (#78).** Each line is now the tag
  and then the digest to pin it by (`<image>:<tag>  <image>@sha256:…`), under
  a header that says how to pick a `complete:cuda-sm<NN>` variant with
  `nvidia-smi --query-gpu=name,compute_cap --format=csv` and that the portable
  `complete:cuda-X.Y.Z` has no architecture-specific kernels. Up to 6.2.0 a
  line held the digest alone, so the six `complete` digests could not be told
  apart. A script that read each line as one image reference now reads the
  second field. A minor change: the old form was never documented. The
  two-field grammar, and `SHA256SUMS`, are a contract from this release on,
  and changing either is now major (`VERSIONING.md` → *What counts as major*).
- **CI runs with a read-only token by default (#121).** `ci.yml` and
  `nightly.yml` set `permissions: contents: read`; only the jobs that push to
  GHCR get `packages: write` (and `build-cuda` `actions: write`, to clear the
  Actions cache), and no checkout keeps the token in `.git/config`. The
  actionlint image is pinned by digest and mounts the repo read-only.

### Fixed

- **A root start no longer exits on a read-only or root-squashed volume, and
  changes a volume root's owner only when it differs** (#113, #114). The
  entrypoint's non-recursive `chown` of `/app`, `/app/ComfyUI` and the seven
  volume roots now runs only when the owner isn't already `PUID:PGID`, so a
  bind-mounted host directory that already has the right owner is left alone,
  and a `chown` that fails (`:ro` mounts, root-squashed NFS, or `/app` under a
  `--read-only` root filesystem) prints a warning instead of stopping the
  container under `set -e`. `PUID` and `PGID` with leading zeros (`01001`) are
  read as plain decimal.
- **A root start keeps the container's supplementary groups** (#122). gosu
  dropped Docker's `group_add` / `--group-add` GIDs, which `core-amd` and
  `core-intel` use for `/dev/dri` and `/dev/kfd`. The entrypoint now adds the
  runtime user to every group it was started with (other than 0 and `PGID`),
  naming a GID that has none `comfy-<GID>`, and hands gosu the UID alone so it
  applies them. When `PUID` belongs to an existing user whose own group isn't
  `PGID`, it warns and runs without them. The non-root path already kept them.
  Not verified on AMD or Intel GPU hardware.
- **`performance.md` says the VRAM flags are GPU-only** (#116): `--lowvram`,
  `--novram`, `--highvram` and `--gpu-only` in `CLI_ARGS` make ComfyUI exit on
  the CPU image, which always passes `--cpu`.
- An invalid `PUID` or `PGID` now says it must be a non-negative integer, not a
  positive one: `0` was always accepted (#117).
- **A release no longer pushes images that fail to boot (#138).** On a `v*`
  tag a `smoke-gate` job runs the core-cpu boot smoke before anything pushes,
  and every job that pushes needs it, so a failure holds back every image as
  well as the GitHub Release. Before, `smoke-cpu` gated only the Release while
  the builds pushed in parallel. PRs and `main` still run `smoke-cpu`; both
  jobs run the same steps, from `.github/actions/smoke-cpu`.
- **The nightly no longer overwrites the `*-cache` tags (#176).** It pushed
  them with cache-less images built from upstream master, so the next build
  that imported them (every `cuda-arch` build, and the weekly rebuild) rebuilt
  the shared layers. Only CI on `main` and on tags writes them now.

`tests/smoke/run.sh` (`make smoke`, CI's `smoke-cpu`) boots the image once more
as root, with `/app/models` mounted read-only from a source another UID owns,
`--group-add 44 --group-add 12345` and `COMFY_ENABLE_MANAGER=Yes`, and fails
unless it answers, the source keeps its owner, ComfyUI has both groups, and
Manager's `/v2/manager/version` answers.

### Documentation

- **Why a stop takes the full grace period, and a `SIGINT` opt-in (#120).** The
  images behave as before. ComfyUI runs as PID 1 and installs no `SIGTERM`
  handler, so it ignores `SIGTERM`, the default stop signal. Every `docker stop`,
  `docker restart` or pod deletion waits out the grace period (10 s in Docker and
  Compose, 30 s in Kubernetes) and ends in `SIGKILL`, exit 137. That is kept on
  purpose: during the wait, a running prompt can finish and save its outputs. The
  runtime contract has a new *Stopping* section documenting the opt-in,
  `stop_signal: SIGINT` in Compose or `docker run --stop-signal SIGINT`. It stops
  an idle ComfyUI in about 2 s with exit 0, but abandons a running prompt, which
  can exit 139 with a crash trace, and a stop during startup exits 130. The
  smoke test checks the idle opt-in in both UID modes: exit 0 within 5 s. The
  node-pack override, `examples/core-cpu/docker-compose.dev-pack.yml`, sets
  `stop_signal: SIGINT`, so a `docker restart` while developing a pack takes
  about 2 s rather than the grace period.
- **Sharing storage between several ComfyUI installs.** The data guide has a
  new *Sharing Storage Between Installs* section. Each install keeps its user
  directory (`comfyui.db`, settings, Manager state) local, never on NFS. Input,
  output and the workflow library live on the network share, and every install
  writes to one output folder under its own `<who>/<topic>/` filename prefix,
  because ComfyUI picks the next file number from a directory listing. Models
  are searched local first (`is_default`, the download target), then a
  read-only managed catalog, then a shared writable test-models folder. The
  section has an `extra_model_paths.yaml` example, the matching ComfyUI flags
  for desktop installs, and a warning about custom nodes that write sidecar
  files next to read-only models.

## 6.2.0 — 2026-10-20

### Added

- **comfyrelay reads and saves the user's workflows (#216).** Three tools reach
  the files the editor's workflows sidebar opens (`user/default/workflows`),
  through ComfyUI's own `/api/userdata` routes: `workflow_list_saved` and
  `workflow_get_saved` in the `read` profile, and `workflow_save` in `run`.
  `workflow_validate` and `workflow_run` also take a saved workflow by name
  (`saved`), so a run needn't carry the graph. Saving onto an existing name
  needs `overwrite: true`; without it the save is refused with
  `workflow_exists`. `workflow_save` takes the UI format only, because the
  sidebar opens an API-format file as an empty canvas (frontend 1.53.6), and
  writes JSON as the editor does, so a workflow read and saved unchanged keeps
  its bytes. Names are checked before any request (no `..`, absolute paths,
  backslashes, `%` or control characters; a `.json` suffix), and reads and
  writes are capped at 2 MiB, listings at 200. The relay's README has the
  details, and the workflows skill has a new `saved-workflows` guide.
- **Optional output links in comfyrelay** (#233). Set `COMFYUI_PUBLIC_URL` to
  a client-accessible ComfyUI base, including a proxy path prefix, to receive
  an absolute `view_url` per file from `workflow_outputs`. Unset, it is null;
  existing `view_path` and the 5,000,000-byte inline limit remain. Both
  known-size and streamed `output_too_large` errors include the delivery
  fields. This does not publish files or grant access: operators supply the
  route and authentication. The relay never fetches the public URL or
  derives it from the internal URL, and refuses ambiguous or credential-bearing
  public bases without printing their values.

### Changed

- **comfyrelay's failed calls are only their JSON** (#217). The text no longer
  starts `Error executing tool <name>: `; it is just
  `{"error": {"code", "message", "retryable"}}`, and the same object is the
  result's `structuredContent`. Arguments a tool's input schema refuses now
  fail the same way, as `invalid_arguments`, instead of as bare text. A client
  that reads the JSON from its first `{` works with both. An unknown tool and
  a crash keep the SDK's answer.
- **`workflow_rejected` says nothing was queued** (#217). The error adds
  `queued: false`, and its message says there is no run to follow or collect.
  Its `job_id` stays, for clients that read it, and still only records the
  refusal. `queued` is on that immediate error only: a refusal that comes
  after `workflow_run` has returned (ComfyUI took over 30 seconds to answer)
  shows in `job_status` as `failed` with `comfyui_state: rejected`, as before.
- **`docs_search` ranks exact matches first** (#217). A query word typed like
  a name, with a capital after its first letter (`lastGroupId`, `KSampler`),
  all capitals (`VAE`) or a `_` or `.` (`workflow_templates`), ranks the
  sections that have it exactly as typed first, case included, and among
  those the ones with it in their title, heading or path; `EmptyLatentImage
  width` now finds `EmptyLatentImage`'s own page before
  `StableCascade_EmptyLatentImage`'s. Lowercase and sentence-case words
  (`lora`, `Upscale image`, `Load Checkpoint`) keep the stemmed order, since a
  capital on the first letter alone is how a sentence starts. Each hit's new
  `exact` says whether it has every word as typed.

### Fixed

- **comfyrelay never offers a pathologically long `class_type`** (#206). A
  custom node with class names of about 200,000 characters made one
  `node_describe` batch about 20 MB. `node_search` hits and `node_describe`'s
  suggestions now skip any class whose `class_type` is over 120 characters,
  which can't be cut and still name the class, and `skipped_long_names`
  counts them. This is a minor change (owner, #241): a cap that leaves out
  only ComfyUI-supplied items too large to use whole, and counts them, isn't a
  narrowing, which `VERSIONING.md` now says.
- **`check` refuses a direct-URL source with no `sha256:`** (#230). The
  manifest schema only described the requirement, so `check` passed such a
  manifest and `resolve` then failed with ``a direct URL needs `sha256` in the
  manifest``. The schema now requires it, so `check` and `resolve` both exit 1
  on it, offline and before any network call, saying the source needs
  `sha256`. No `resolve` has ever locked such an entry. A manifest that carried
  one outside every profile it resolved did pass, and now fails as a whole.
  *Migration:* add `sha256: <hash>` to each `https://` entry that has none, or
  remove the entry.

## 6.1.0 — 2026-10-18

### Upgrading from 6.0.0

Packs installed on 6.0.0 or earlier had their Python dependencies in the old
container's layer, so a pack that needs a package the image doesn't ship shows
`IMPORT FAILED` in the log after the upgrade. Run this once, as the runtime user,
then restart ComfyUI; from then on those dependencies live in the node venv on the
`user` volume and survive a recreate:

```sh
docker exec -u "$PUID:$PGID" comfyui cm-cli restore-dependencies --user-directory /app/user/__manager
docker restart comfyui
```

`comfyui` is your container's name. See the runtime contract's *The Node Venv* →
*When the Image Changes*.

### Added

- **Custom-node dependencies survive a recreate (#115).** ComfyUI now runs from a
  venv on the `user` volume, `/app/user/__node_venv`, layered over the image's, so
  the Python packages Manager, `cm-cli` or `pip` install for custom nodes persist
  and the image's venv is never changed. On by default; `COMFY_ENABLE_NODE_VENV=false`
  turns it off. With it on, startup sets Manager's `use_uv` and
  `use_unified_resolver` to `False`, since uv can't see the image's packages
  through the layer. See the runtime contract's *The Node Venv*, including how to
  recover after an image update.
- **`COMFY_MANAGER_SECURITY_LEVEL` (#125)**, an opt-in that writes Manager's
  `security_level` at start; unset, nothing changes. On these images only
  `strong` changes anything: it closes Manager's reboot, uninstall and settings
  routes. Installs over HTTP stay refused at every level. The runtime contract's
  *Manager Security* now warns that Manager's reboot route is open to anyone who
  can reach port 8188.
- **`workflow_validate` reports what any workflow needs (#213).** Its new `requirements`
  field is the template runnability check applied to any graph, UI or API format, on the
  `mcp` and `mcp-convert` images. It lists missing node classes (with the pack a UI node
  names, or close names), missing models (folder, a UI node's source URL, or close names
  among the loader's files), models present only under another path (`found_at`), and
  missing input files. Every missing model has a `source`: the workflow's declaration,
  else a stock template on the instance that declares that file (matched by file name;
  its folder is proposed only when the graph's loader agrees with it), else `null`, with
  a note on how far the templates were checked. It adds `comfy.yaml` and `custom_nodes`
  proposals for a human to apply. Whenever something couldn't be checked, `satisfied` is
  `null` rather than `true`, and `notes` says what. One example is a UI graph's widget
  values on `mcp`, which doesn't convert. It is additive: `valid`, `runnable` and every
  argument are unchanged, and a report that can't be made is left out
  (`requirements_unchecked`), never failing the call. The `comfyui-workflows` guides say
  how to use it.
- **`workflow_validate` names a converted UI graph's uninstalled classes (#231).** The
  `missing_node_type` error for a node `mcp-convert` converted with no `class_type` now
  carries the class from the UI graph, subgraphs included, with close names.

- **The agent harness has a second tier, which measures workflow development (#212).**
  T7 (author a txt2img workflow from a template, then change it), T8 (fix a graph
  with four faults) and T9 (edit a saved workflow in ComfyUI's user data) run Stable
  Diffusion 1.5 on CPU, which their setups fetch with `comfyctl fetch` from a lock in
  `tests/agent-tasks/models/`. Each check grades what ComfyUI ran and saved. The
  harness's MCP client now logs each call an agent makes, and the scorecard records
  those counts, plus the tokens and tool calls the lead reports (`external.sh check
  --tokens N --tool-calls N`). Nothing published changes.
- **The agent harness repeats runs and compares them (#221).** `external.sh check
  --batch <label>` labels a run, the scorecard records the label, and `external.sh
  summary` and `external.sh compare` report the passes and the median, min and max per
  batch, then whether two batches differ. The README gives the procedure: 5 runs per
  arm. T7 now also accepts the prompt on `BasicGuider`'s `conditioning` and
  `DualCFGGuider`'s `cond1` (#220). `compare` judges each task on one number named in
  advance, and counts it over passing runs only. Both commands read the committed
  baseline, `tests/agent-tasks/baselines/baseline-6.0.0.csv` (5 runs each of T7–T9),
  beside the run scorecards. Nothing published changes.
- **The agent harness has T10, which judges the requirements report (#213), and interleaves
  the arms it compares (#212).** T10 gives the agent two workflows, one in API format and
  one in UI format, with different needs. Between them they lack four models in three
  folders, one of them declared only by a stock template and one declared by nothing.
  They also lack three node classes from a git pack and a registry pack, one inside a
  subgraph, and have two models that are on disk only in a subfolder. Without changing
  the instance, the agent reports each workflow's needs, fixes the two model values, and
  drafts `comfy.yaml` entries and a `custom_nodes` entry. The check grades those files,
  and validates the entries with comfyctl. The README's *Repeating runs* now requires the
  two arms to run interleaved in one session, with `COMFYRELAY_IMAGE` switched for each
  `up`. `external.sh up` and `check --batch` refuse a run whose relay image isn't the
  one its batch ran that task on. T10 is judged on the tokens an agent spends,
  pre-registered before its confirmatory run. Nothing published changes.

### Changed

- **`comfyctl` and `comfyrelay` now require `typer>=0.27.3`** (was `>=0.16.0`, #202). 0.27.3
  escapes terminal control characters in its error messages. A wheel installed into an
  environment with an older typer upgrades it.
- **ComfyUI runs under the node venv's interpreter**, `/app/user/__node_venv/bin/python`,
  not `/app/.venv/bin/python`, and that venv's `bin/` is first on the image's
  `PATH`. Startup repairs it at every start, and falls back to the image's venv
  with a `WARNING` rather than failing.
- **Manager's `use_uv` and `use_unified_resolver` are forced to `False`** in
  `/app/user/__manager/config.ini` while the node venv is in use. A file that
  can't be parsed or written gets a `WARNING`, never a failed start. Startup then
  checks what Manager will really use, and runs from the node venv only when
  `/app/user/__manager` is writable or already holds Manager's subdirectories
  (otherwise Manager reads a config elsewhere that defaults to uv) and both keys
  read back as `False`; anything else falls back to the image's venv with a
  `WARNING` (#223, #226).
- **The node venv's `uv` refuses the `uv pip` commands that change packages**:
  any `install`, `sync` or `uninstall` after a `pip` argument, wherever options
  sit, because uv can't see the image's packages through the node venv. Every
  other `uv` command, Manager's `uv pip freeze` included, passes through
  (#223, #226).

## 6.0.0 — 2026-10-11

### Breaking

comfyfetch is fully absorbed into comfyctl (#197): the code, the wheel and the
image. The absorption itself keeps `comfyctl fetch`'s verbs, flags, output and
exit codes, and the manifest and lock formats, as they were; the changes to
`resolve`, `check`, `fetch` and the formats listed after it are separate. What
moved:

1. **The `fetch` image is gone; the `comfyctl` image replaces it.**
   `ghcr.io/pixeloven/comfyui/fetch` publishes no new tags. Pull
   `ghcr.io/pixeloven/comfyui/comfyctl` instead, with the same tag scheme:
   `<sha8>` and `latest` from `main`, `X.Y.Z` and `X.Y` from a release. Pin it
   by digest, as before; the release's `IMAGE-DIGESTS.txt` lists it.
   **The entrypoint is now `comfyctl`, not `comfyctl fetch fetch`,** so name the
   group and the verb in the arguments:

   | before (`fetch` image) | after (`comfyctl` image) |
   |---|---|
   | `docker run <image> /lock.yaml /app --apply` | `docker run <image> fetch fetch /lock.yaml /app --apply` |
   | `args: ["/lock.yaml", "/app", "--apply"]` in a Job | `args: ["fetch", "fetch", "/lock.yaml", "/app", "--apply"]` |
   | `--entrypoint comfyctl <image> fetch check …` | `<image> fetch check …` |

   A Kubernetes `command: ["comfyctl", "fetch"]` override still works as it is;
   change only the image. Old arguments on the new image fail at once with exit
   2, and new arguments on the old image do too, so a half-done migration
   doesn't fetch the wrong thing. Building from source, `docker buildx bake
   comfyctl` replaces `bake fetch`, and the bake variable `COMFYCTL_VERSION`
   replaces `FETCH_VERSION`.

2. **The examples' `fetch` service runs the `comfyctl` image, chosen by
   `COMFYCTL_IMAGE`.** Its command is now
   `["fetch", "fetch", "/comfy-lock.yaml", "/app", "--apply"]`.
   **`COMFY_FETCH_IMAGE` is renamed `COMFYCTL_IMAGE`, and the examples no longer
   read the old name:** a pin left in `COMFY_FETCH_IMAGE` is silently ignored,
   and the service runs `comfyctl:latest`. Move the pin to `COMFYCTL_IMAGE`,
   pointing at `ghcr.io/pixeloven/comfyui/comfyctl` (a digest of it, if you
   pinned one), and delete the old line.

3. **The release ships one wheel.** There is no
   `comfyfetch-X.Y.Z-py3-none-any.whl` any more, and `SHA256SUMS` lists the
   `comfyctl` wheel alone. Install it without `--with`:

   ```sh
   v=6.0.0
   uv tool install "https://github.com/pixeloven/ComfyUI-Docker/releases/download/v${v}/comfyctl-${v}-py3-none-any.whl"
   ```

   An existing `uv tool install … --with <comfyfetch wheel>` install keeps
   working until you upgrade it. Reinstall with the line above, which leaves
   comfyfetch out.

4. **`services/fetch` is gone from the repository.** A
   `uvx --from 'git+https://github.com/pixeloven/ComfyUI-Docker@<tag>#subdirectory=services/fetch' …`
   line works only for tags up to 5.x. Use `#subdirectory=services/comfyctl` and
   the `comfyctl` command:

   ```sh
   uvx --from 'git+https://github.com/pixeloven/ComfyUI-Docker@v6.0.0#subdirectory=services/comfyctl' comfyctl fetch --help
   ```

   Code that imported `comfyfetch` imports `comfyctl.fetch` instead (for
   example `from comfyctl.fetch.cli import app`). The Python API was never a
   contract, but that is the new path.

5. **The comfyfetch name is gone from what comfyctl emits, too:**
   - `facts` sidecars now open with `# GENERATED by comfyctl fetch facts`. An
     existing sidecar gets that one-line header diff the next time `facts`
     runs. The absorption changes only that line; #153 below also rekeys
     `files:`.
   - The HTTP `User-Agent` is `comfyctl/<version> (+https://github.com/pixeloven/ComfyUI-Docker)`,
     where it was `comfyfetch/<version> (…)`. Update any proxy or allowlist
     rule that matches it.

`comfyctl fetch` behaviour that changes, each fixing a consumer report:

- **Every `comfyctl fetch` verb follows one exit-code rule** (#152, #154):
  2 for a wrong request (bad or conflicting flags, a missing file or
  directory, an unknown profile, a `--store` that isn't a ComfyUI root, an
  unusable `-O`), and 1 for input content that is bad or for any
  verification, resolution or fetch failure. Each code that moves is in its
  own entry below.
  *Migration:* treat 2 as "fix the command line" and 1 as "fix the input, or
  retry the failure", in anything that branches on the exit code.

- **`facts` sidecars key `files:` by install path, not basename** (#153). Two
  files with the same name, such as two `qwen_3_4b.safetensors` from different
  repos, each get their own header and hash; before, one got the other's facts.
  A `--headers` file is keyed the same way, by the path relative to the ComfyUI
  root, and a basename key exits 1.
  *Migration:* regenerate every sidecar with `comfyctl fetch facts`, and key
  any `--headers` file by `models/…` path.
- **`facts --store` takes the ComfyUI root, not `models/`** (#153), as `fetch`
  does. Given a directory with no `models/` inside, it exits 2; a `--headers`
  key that doesn't start `models/` exits 1. Before, such a store matched
  nothing and wrote empty sidecars with exit 0. A `--headers` value of `null`
  is an empty header; any other value that isn't an object exits 1.
  *Migration:* pass `--store /workspace`, not `--store /workspace/models`.
- **`fetch` fails on an entry with no SHA256** (#158). The entry is still
  refused, but it counts as `failed`, not `skipped`, and the run exits 1, dry
  run or `--apply`. Its line reads `FAILED  <model>: no SHA256 in the lock, …`
  where it read `SKIP    <model>: …`.
  *Migration:* resolve the lock again so every entry has a `SHA256` hash, or
  drop the entry; match `FAILED`, not `SKIP`, in anything that greps the line.
- **An unknown `--profile` with `resolve --from-lock` exits 2**, as it does
  without `--from-lock` (#152, #154). It exited 1.
  *Migration:* treat exit 2 as the bad-profile case in anything that checked for 1.
- **Under `-o json`, `fetch`'s per-entry lines and `resolve`'s `UNRESOLVED`
  lines go to stderr** (#152), as plain text, where json mode dropped them. stdout
  still carries only the JSON result.
  *Migration:* a caller that merges stderr into stdout (`2>&1`) before parsing
  the JSON must stop merging, or read stdout alone.
- **A direct-URL source needs `as:` or `file:`** (#161). Without either, the
  lock's path was the `install` directory, and `fetch` wrote the model over
  it. The manifest schema now refuses the entry, so `resolve` and `check`
  exit 1. For a URL with `file:` and no `as:`, the lock's `model:` is
  now `file`'s basename, matching its path, where it was the URL's.
  *Migration:* add `as: <filename>` to each `https://` entry that has neither.
- **`as:` and `file:` can't be empty or end in `/`** (#161). `as` may still
  name a subdirectory (`as: sub/x.safetensors`). An `as: sub/` used to resolve
  to a directory path that `check` then refused.
  *Migration:* name the file in `as`, not just its directory.
- **A lock's `paths[].path` must name a file:** the schema refuses a path
  ending in `/` (#161), so `check` and `fetch` do too.
  *Migration:* re-resolve a lock that has one, after adding `as:` as above.
- **No path can leave the ComfyUI root.** `install`, `as`, `file` and a lock's
  `paths[].path` refuse (exit 1) empty, `.` and `..` segments, any `\` (a
  separator on Windows), and in `as` and `file` a leading `/`. `fetch` refuses any lock path
  that would land outside the root it was given, even from a lock that skipped
  the schema. A lock could otherwise write anywhere the fetching user can. A
  symlinked directory under the root is still followed, by design: pointing
  `models/` at a shared store is the deployment's choice. An extra copy
  (`paths[1:]`) replaces a symlink at its destination instead of writing
  through it.
  *Migration:* rewrite such a path with no empty, `.` or `..` segment, no
  `\`, and no leading `/` in `as` or `file`; nothing in a normal manifest
  uses one.
- **One lock entry per install path** (#160). A file two groups declare
  identically is resolved once and locked once, by `resolve` and by
  `--from-lock`. "Identically" ignores `x-` keys, a missing `revision`
  equals `main`, an `as` equal to `file`'s basename equals none, a direct
  URL named by `as: x` equals one named by `file: x`, and a `sha256` is
  compared without case. Two groups declaring different files at one path
  make `resolve` report the path as unresolved and exit 1, and `check`
  report `CONFLICT <path>`, each naming the groups and the keys that differ.
  `check` also fails a lock listing a path twice (`DUPLICATE <path>`), and
  `--from-lock` refuses a parent that lists a selected path twice. A lock no longer contains YAML
  anchors or aliases.
  *Migration:* give the clashing files different `as:` names or install
  directories, then re-resolve any lock `check` now reports as `DUPLICATE`.
- **`resolve` validates before it resolves** (#154): the manifest against
  the schema and the semantic checks `check` runs, and a `--from-lock` parent
  against the lock schema. A problem exits 1, as in `check`, with the list on
  stderr, plus `{"problems": [...], "ok": false, "lock_written": false}` under
  `-o json`. Before, it was a `KeyError` traceback, or no error at all for a
  semantic problem such as a capability no profile can satisfy. Profile
  faults (a name that is both a profile and a model group, a cycle, or an
  unknown member) are semantic problems too: up to 5.x `resolve --profile`
  exited 2 for them, and from 6.0 it exits 1.
  *Migration:* run `comfyctl fetch check` on the manifest and fix what it
  reports; treat exit 1 from `resolve` with `problems` and no `failures` as
  "fix the input", and expect 1, not 2, for a profile fault.

### Added

- **`comfyctl fetch facts SOURCES --check`** (#155): an offline freshness gate
  for committed `.facts.yaml` sidecars. It exits 1 when a sidecar has no sibling
  lineage, or names a file its lineage doesn't declare. It takes no lock, store
  or network.
- **`comfyctl fetch check --parent PARENT --subset-only`** (#157), for a derived
  lock narrower than any profile. The lock must still be a verbatim subset of
  the parent and hold nothing undeclared; a declared file it lacks is listed
  under `narrowed` in the JSON result instead of failing as `NOT LOCKED`.
  Without `--parent` it exits 2.
- **A hash-locked requirements file in each release** (#175):
  `comfyctl-X.Y.Z-requirements.txt` pins every comfyctl dependency to the
  version and hashes in `services/uv.lock`, and names the wheel by its release
  URL and hash. It is attested like the wheel and listed in `SHA256SUMS`. With
  it, a pip or uv install checks every file it puts in the environment:

  ```sh
  v=6.0.0
  python3 -m venv ~/.local/share/comfyctl
  ~/.local/share/comfyctl/bin/pip install --require-hashes \
    -r "https://github.com/pixeloven/ComfyUI-Docker/releases/download/v${v}/comfyctl-${v}-requirements.txt"
  ```

  The comfyctl README's install section has the uv equivalent, and how to
  verify the file's attestation first.
- **comfyrelay `node_describe`: several classes per call, and help optional**
  ([#169](https://github.com/pixeloven/ComfyUI-Docker/issues/169)). `class_types` (up to 20, instead of
  `class_type`) answers `{nodes, unknown, failed, omitted}`: an unknown class is listed in `unknown` with
  `unknown_node_class` and its `suggestions`, a class ComfyUI fails to describe in `failed`, and the call still
  succeeds. A batch's `nodes` take at most 40,000 characters of the answer: help is dropped first
  (`help_omitted`), and only then classes (`omitted`, to ask for alone). `include_help: false` leaves the help
  pages out. Both are optional, and a `class_type` call answers as before.
- **`comfyctl fetch resolve -O/--out PATH` and `--header FILE`** (#159), as
  `build` has. `-O` writes the lock through a sibling file and a rename only
  once every source has resolved, so a failed resolve leaves the existing lock
  untouched, where `> lock.yaml` leaves it empty. `--header` prepends a file
  verbatim. Under `-o json`, `-O` writes the lock and the result gains `path`.
  A symlinked `--out` is written through, and an existing file keeps its
  permissions. `-O` exits 2 before resolving anything when it names a
  directory, a directory that is missing or not writable, the manifest, or the
  `--from-lock` parent. stdout stays the default.

### Changed

- **Docker Hub images come through `mirror.gcr.io`**, Google's Docker Hub mirror, because Docker
  Hub's anonymous pull limit was failing CI, `main`'s publishing runs included. The bases
  (`ubuntu:24.04`, `nvidia/cuda:13.0.2-base-ubuntu24.04`, `python:3.13-alpine`, and
  `python:3.13-slim` at the same digest), CI's actionlint and the BuildKit image `setup-buildx-action`
  starts all keep their tags and digests, so the published images' layers don't change.
- **The `comfyui-workflows` guides: a `custom_nodes` lock entry, and what `workflow_validate` doesn't check**
  ([#169](https://github.com/pixeloven/ComfyUI-Docker/issues/169), [#145](https://github.com/pixeloven/ComfyUI-Docker/pull/145)).
  `models-and-nodes` shows the fields of a node pack's entry: `git_custom_nodes`, keyed by repository URL,
  with `hash` and `disabled`, and `cnr_custom_nodes`, a registry id mapped to its version, as ComfyUI-Manager's
  snapshot has them. It also notes that `comfyctl fetch resolve` doesn't write that section.
  `errors-and-validation` opens by saying that a graph `workflow_validate` calls `valid` and `runnable` can
  still be rejected by ComfyUI for an input or link type, as T4's is.
  `comfy-manifest`'s "never hand-edit a lock" now names `custom_nodes` as the one exception, since nothing in
  `comfyctl` generates it, and its `resolve` example says that regenerating drops that section.

### Fixed

- **Three last tracebacks under `-o json` are gone** (#209). Each exited 1
  with an empty stdout. `fetch` now refuses a lock path, or an extra path
  (`paths[1:]`), that names an existing directory before it downloads, as
  `FAILED  <model>: <path> is a directory`, and leaves no `.fetch-tmp`
  behind. A dry run, which exited 0 for such a path, now fails it too, with
  exit 1. A `resolve --header` or `build --header` file that isn't UTF-8 text
  exits 1 with the reason. Each writes the JSON result like every other
  failure.
- **`resolve` needs no temp directory, and a network error fails one entry,
  not the pass.** Hashing a `gh:` asset with no digest, or an `hf:` file
  outside LFS, copied the body into a temp file nobody read, so under a
  read-only root `resolve` crashed with a traceback and stopped the pass. It
  now streams the body through the hash. A connection error, timeout or HTTP
  error on any source (`hf:`, `gh:`, `civitai:` or that download), and an
  API body that isn't the JSON expected (an HTML proxy page, a missing key),
  is reported as that entry's unresolved source, and the rest of the pass
  continues.
- **The `comfyctl` image installs from `services/uv.lock`** (#177), hash-checked,
  as the `mcp` image does, where the `fetch` image ran `pip install` against
  PyPI's latest versions. (A wheel install still resolves its dependencies at
  install time; #175 covers that.)
- **Every example's `.env.example` documents `COMFY_IMAGE` and
  `COMFYCTL_IMAGE`**, with their defaults (#118).
- **`core-amd` and `core-intel` declare `comfy_network`** (#119), so
  `docker compose --profile models` no longer fails there. `make validate` and
  CI now check every example with `--profile models`.
- **`comfyctl fetch -o json` always writes a JSON result** (#152). A failed
  `resolve --from-lock`, `build` or `build --check` exited 1 with nothing on
  stdout or stderr, and a bad request wrote only to stderr. Each now writes one
  JSON object to stdout, with `"ok": false` and the reasons in `problems`, and
  the reason to stderr too. `fetch`'s result gains `ok`, and a full `resolve`'s
  gains `ok` and `problems`. An input that isn't readable YAML (or `--headers`
  JSON), or a manifest that isn't a mapping, exits 1 the same way instead of
  with a traceback.
- **`FETCH.md` lists what `resolve` actually reads** (#162). It claimed file
  sizes; `resolve` reads none, and no output reports bytes.
- **The runtime contract's *The `comfyctl` Image* is more complete.** The Tags
  row names `comfyctl:cache`, the build cache, which is not for pulling.
- **comfyrelay: display names are cut to 120 characters** (#169) in `node_search`, `node_describe` and its
  suggestions, since they come from ComfyUI.
- **comfyrelay `node_describe`: help fetches are bounded** (#163, #169). A call's help fetches get 5 s in all;
  after that help is left out, and `help_omitted` says why, instead of the call waiting on ComfyUI.
- **comfyrelay `workflow_run`: a rejected run says it was never queued** (#169). `workflow_rejected` still
  carries a `job_id`, which only repeats the rejection; its `job_status` now reports `comfyui_state: "rejected"`
  instead of `submitting`, also when a cancel meets the rejection.

## 5.2.0 — 2026-10-09

### A new image: `mcp-convert` (#167)

`ghcr.io/pixeloven/comfyui/mcp-convert` is comfyrelay with a headless Chromium,
so agents can hand it the editor's UI-format workflows. It converts them with
the instance's own frontend, which makes each conversion what Export (API)
would write. It is published with the same tags as `mcp`. The `mcp` image has
no browser; opting in means switching the image.

- `template_get` takes `format: "api"` and returns the template converted.
- `workflow_validate` and `workflow_run` take a UI-format graph, convert it
  first and report `converted_from_ui`; `workflow_validate` returns the API
  graph it checked. `workflow_run` refuses a UI graph with partner-API nodes
  before it converts it.
- A conversion that can't run fails with `conversion_unavailable`, and one the
  frontend rejects with `conversion_failed`, each with the reason. There is no
  fallback converter. `server_info.capabilities.conversion` says whether the
  server converts, and if not, why.
- On the `mcp` image these tools behave as before: a UI graph is refused as
  `invalid_workflow`, and `template_get` with `format: "api"` fails with
  `conversion_unavailable`.

**Also in the `mcp` image,** which shares the server:

- The tools gain the `format` argument and the `converted_from_ui`, `workflow`
  and `workflow_omitted` fields, and `server_info.capabilities.conversion`
  says the server doesn't convert, and why.
- The server instructions name the `workflow-formats` guide
  (`docs_guide("workflow-formats")`) for converting a UI workflow by hand.
- Once `serve` has read its settings, it removes `COMFYUI_MCP_HTTP_TOKEN`, and
  a `COMFYUI_URL` with credentials, from its own environment, so nothing it
  starts inherits them.

**The browser is locked down.** It has no network of its own: the relay
fetches the paths the frontend needs from `COMFYUI_URL` with `GET`s and hands
them over, and refuses everything else, so it never writes to ComfyUI and
never reaches another host. A Load3D graph, which uploads as it is exported,
fails to convert for that reason. Chromium runs without its sandbox, beside
the relay's token. A ComfyUI started with `--multi-user` isn't supported. The
runtime contract's *The `mcp-convert` Image* has the details.

`mcp-convert` is probed and published by CI jobs of its own, so a failure in
it never holds back the `mcp` image.

A CI workflow of its own, which publishes nothing, converts every open template
through it and checks each against the frontend's own export and ComfyUI's
validation (#167's D8), when the ComfyUI pin, the converter or the image changes.

**Sizing.** About 304 MB to pull (`mcp`: 63 MB). It idles at about 100 MB
until the first conversion starts the browser (about 5 seconds), then at about
1.1 GB with the default 2 tabs, up to 2.4 GB over a long run. Give it at least
3 GiB. It needs a writable `/tmp`; with a read-only root, mount a tmpfs there.
New variables: `COMFYUI_MCP_CONVERT` (on in this image) and
`COMFYUI_MCP_CONVERT_PAGES` (default 2).

### A smaller `tools/list` (#169)

comfyrelay's tool list drops from about 54 KB to 15 KB with the default
profiles (`read` alone: 35 KB to 9 KB). It no longer advertises an
`outputSchema`, which was two thirds of it, and the descriptions are shorter.
Tool results, arguments and profiles are unchanged.

## 5.1.0 — 2026-10-04

### ComfyUI v0.38.0

The stable ComfyUI pin moves from `v0.37.0` to `v0.38.0`
([upstream release](https://github.com/Comfy-Org/ComfyUI/releases/tag/v0.38.0),
commit `6b747c0428c343e1417219641db93a4fb7cb69ae`). This includes MiniMax-H3
Fun-ControlNet Union 2.0's ten-block injection and post-normalization inpainting
mask support, H3 tiled-VAE blending and an offloaded-VAE crash fix. It also adds
Qwen-Image 2.1 Fun Union ControlNet, tiny-VAE support, RGBA reference-image fixes,
and optional `start_percent` / `end_percent` inputs on the Qwen
DiffSynth and Fun ControlNet apply nodes. The frontend moves to 1.53.6 and
workflow templates to 0.11.70; asset scanning and SQLite lock handling improve.

**Workflow compatibility:** upstream removes the deprecated `OpenAIVideoSora2`
partner-API node ([#16609](https://github.com/Comfy-Org/ComfyUI/pull/16609)).
Existing workflows that use it will need migration; this pin bump does not
promise compatibility for every historical upstream node.

The CUDA base, torch index and architecture-specific SageAttention wheel URLs
and checksums are unchanged. The image names, volume paths, UID behavior,
credentials and MCP transport contract remain unchanged.

### Changes since 5.0.0

- `comfy-cli` installs now reach the custom-node volume through
  `/app/ComfyUI/custom_nodes` → `/app/custom_nodes`. Do not mount over the symlink
  or add it to `extra_model_paths.yaml`; install as the runtime UID, not root.
- The published MCP image explicitly refuses the unimplemented `develop`
  profile. The experimental node-pack development template and T7 are withdrawn
  pending the scope review in [#180](https://github.com/pixeloven/ComfyUI-Docker/issues/180).
- Consumer guides and local skills clarify workflow and custom-node boundaries.
  The external-agent evaluation harness now supports artokun and comfy-mcp as
  well as comfyrelay, resets task/server state, adds the neutral T6 comparison,
  and avoids sending probe bearer tokens through environment-configured proxies.
- **comfyrelay `template_search`: `runnable_only`, and runnability for every match**
  ([#167](https://github.com/pixeloven/ComfyUI-Docker/issues/167)). `runnable_only: true` returns only
  templates this instance can run now. Among templates matching as many query words, runnable ones rank
  first. A hit's `runnability` is now a summary: `runnable` (`null` when the template, a model folder it
  names or `/object_info` couldn't be read in time, with `unchecked` saying why; the search still answers),
  and for each kind with something missing its `count` and first 3 names; `template_get` keeps the full
  lists. That output change is minor under the new rule in `VERSIONING.md` → *What counts as major*: the
  same information is still returned by another tool of the same server, under the same capability profile.
  That rule also makes removing or renaming a tool argument major, and says the JSON shape of a tool's output
  isn't a contract, so a script that parses it should pin a version. Moving a tool to another capability
  profile, adding a required argument, narrowing what an argument accepts, or changing its default is also
  major; adding something optional stays minor. The result adds `hidden_not_runnable` and
  `unchecked`. Each template's requirements are cached in the relay per installed templates version, so
  only `/object_info` and `/models/<folder>` are read again on each search. The `comfyui-workflows`
  guide's *Converting UI to API* now states the rules the editor's own export follows.
- **comfyrelay `template_search`: follow-ups from the #188 review.** A template whose graph uses a
  partner-API node stays hidden (unless `include_partner_api`) when a model folder it names can't be
  listed, instead of being shown unchecked. `/object_info` gets 15 seconds in `template_search`, after which
  every match is `unchecked: timeout`; `template_get` is unchanged. Each search takes a slot of its own
  before it queues at the relay-wide limit of 8 template fetches, so a short search no longer waits behind
  every template a long cold one still has to read, and a template another search is already fetching is
  waited for rather than fetched twice. An unexpected error reading a template, or checking it against
  `/object_info` (an entry of a shape the check doesn't expect), marks that template
  `unchecked: check_failed` and is logged, instead of failing the search.
- **`comfyui-workflows` guide corrections** (*Converting UI to API*, checked against frontend 1.52.7). A
  widget input linked from a muted node keeps its stored widget value; only a socket-only input is dropped.
  Dynamic prompts apply only to inputs whose spec sets `dynamicPrompts` (CLIPTextEncode's `text`); comments
  (`//`, `/* */`) are stripped first, any `{...}` is resolved even with one option, and only the API graph
  is resolved, not the widget or the saved workflow.

## 5.0.0 — 2026-10-02

### Breaking: the `mcp` image is now comfyrelay

`ghcr.io/pixeloven/comfyui/mcp` keeps its name, its port (`9000`), its path
(`/mcp`), its token variable and `COMFYUI_URL`, but the server inside is
[comfyrelay](services/comfyrelay/README.md), this repository's own MCP sidecar
([#103](https://github.com/pixeloven/ComfyUI-Docker/issues/103),
[#136](https://github.com/pixeloven/ComfyUI-Docker/issues/136)). The
artokun/comfyui-mcp server it packaged since 3.0.0 is retired, with its npm pins
and its build-time probe (`services/mcp/` is gone).

comfyrelay is one server per ComfyUI, run beside it. It never installs,
updates or restarts anything, never runs a partner-API node (those spend
credits), and contacts nothing but its own ComfyUI. Its knowledge comes from the
live instance (nodes, models, templates, node help) and from a docs index built
into the image (docs.comfy.org at a pinned commit, and this repository's guides).
Its tool names are versioned with the image: renaming or removing one is a major
version from now on.

**Unchanged:** the image name and tags, port `9000` (`MCP_PORT`), `MCP_HOST`,
the `/mcp` path, `COMFYUI_URL`, `COMFYUI_MCP_HTTP_TOKEN` sent as
`Authorization: Bearer <token>` or `X-API-Key: <token>` (a request passes if
either header carries it, as with artokun, so a gateway that sends its own
Bearer and this token as `X-API-Key` keeps working), session-based
streamable HTTP, running under any UID with a read-only root filesystem, and
`tini` passing `SIGTERM` on.

**To upgrade:**

1. **Use a token of at least 32 characters.** The server now refuses to start
   with a shorter `COMFYUI_MCP_HTTP_TOKEN`, as it does with none: it exits 2 and
   logs `Refusing to start: COMFYUI_MCP_HTTP_TOKEN is <n> characters, and it
   must be at least 32`. `openssl rand -hex 32` makes one (64 characters). The
   exit code for a missing token is now 2, where artokun's was 1.
2. **Pick the profiles.** `COMFYUI_MCP_PROFILES` chooses which tools exist:
   `read` (introspection and docs) and `run` (validate and run workflows), the
   default being `read,run`. `manage` (v2: changing what's installed, through the
   manifest and lock) and `develop` register no tools yet. A tool outside the
   active profiles isn't listed, and calling it fails as an unknown tool.
3. **Rename the tools in prompts, allow lists and scripts.** No tool name
   carries over. Call `server_info` first; it names the instance, the profiles,
   the tools and the ComfyUI version.

   | artokun (3.0.0 to 4.0.1) | comfyrelay (5.0.0) |
   |---|---|
   | `get_system_stats` | `server_info` (versions, reachability, profiles, tools) |
   | `create_workflow` (node info) | `node_search`, `node_describe` |
   | `create_workflow` (`action:"validate"`) | `workflow_validate` |
   | `enqueue_workflow` | `workflow_run`, which returns a `job_id` |
   | `queue`, `get_history` | `job_status` (a run's `job_id` is its ComfyUI `prompt_id`), and `job_cancel` for runs this server holds |
   | `get_image` | `workflow_outputs` (`fetch=<filename>` returns one file inline) |
   | `upload_image` (into the input directory) | `workflow_upload_input` |
   | `list_local_models` | `model_list` (read-only) |
   | `list_packs` (workflow templates) | `template_search`, `template_get`, each with a runnability check |
   | *(none)* | `docs_search`, `docs_guide` |
   | `list_tools`, `describe_tool`, `call_tool` | *(none: every tool is in `tools/list`)* |

   **No equivalent until v2's `manage` profile:** installs, restarts and model
   downloads: `install_custom_node`, `download_model`, `restart_comfyui`,
   `apply_manifest`, `comfy_cli`, `node_snapshot` and `bisect`. Propose the
   change to the deployment's `comfy.yaml` and lock instead, for a human to
   apply; the server's instructions tell agents to.

   **No equivalent, by design:** one-shot generation and batches
   (`generate_image`, `batch`: build the graph, often from `template_get`, and
   call `workflow_run`), partner-API nodes (`list_api_nodes`), sending outputs
   off the machine (`upload_image`'s output action), registry search
   (`search_custom_nodes`, which reaches the internet), freeing VRAM
   (`clear_vram`), and artokun's local helpers (`calculate`, `get_defaults`,
   `get_workflow`, `save_workflow`, `kitchen`, `model_metadata`,
   `visualize_workflow`, `workspace`). Custom node development (`node_pack`) is
   the future `develop` profile, on a sandboxed instance only.
4. **Drop artokun's variables.** These now do nothing: `MCP_TRANSPORT`,
   `COMFYUI_MCP_TOOL_DENY`, `COMFYUI_MCP_TOOL_ALLOW`, `COMFYUI_MCP_TOOL_PRESET`,
   `COMFYUI_MCP_TOOL_ACTION_ALLOW`, `COMFYUI_MCP_ALLOW_UNAUTH` (there is no way
   to run without a token), `COMFYUI_MCP_FORCE_REMOTE`, `COMFYUI_MCP_ENV_FILE`,
   `COMFYUI_MCP_AUTO_UPDATE_DISABLE`, `COMFYUI_MCP_PANEL_AUTOINSTALL`,
   `COMFYUI_WORKFLOWS_DIR`, `COMFYUI_RESTART_COMMAND`, `COMFYUI_PATH` and
   `COMFY_API_KEY`. What the tool deny list did, the profiles do, and nothing it
   denied exists in comfyrelay. The new variables:

   | Variable | Default | What it does |
   |---|---|---|
   | `COMFYUI_MCP_PROFILES` | `read,run` | The capability profiles |
   | `COMFYUI_MCP_INSTANCE_ID` | the hostname | How `server_info` names this sidecar; set it to something stable if a gateway federates sidecars |
   | `COMFYUI_MCP_MAX_JOBS` | `16` | Workflow runs in flight at once |
   | `COMFYUI_MCP_MAX_LARGE_REQUESTS` | `2` | `POST` requests over 1 MiB handled at once (see *Memory*) |
   | `COMFYUI_MCP_DOCS` | `/opt/docs/docs.sqlite` | The built-in docs index |

5. **Drop the state mounts.** The server writes nothing: a volume or tmpfs at
   `/app` for artokun's state is no longer needed, and `read_only: true` works
   as it is. Saved workflows (`COMFYUI_WORKFLOWS_DIR`) are gone.
6. **Manager is no longer needed by the MCP server.** artokun restarted
   ComfyUI through ComfyUI-Manager's reboot endpoint; comfyrelay restarts
   nothing. `COMFY_ENABLE_MANAGER` is still the ComfyUI images' own setting.

**Memory.** A `run`-profile sidecar idles at about 90 MB, and one maximum-size
upload (10 MiB) peaks at about 150 MB. The new `COMFYUI_MCP_MAX_LARGE_REQUESTS`
admits at most two `POST` requests over 1 MiB at once; one more waits up to 5 seconds,
then gets `503` with `Retry-After: 2` and an error marked `retryable`. Every
chunked `POST` counts as large. A large request whose body stalls gets `408` and
gives its slot back: retryable after 30 seconds with no data, and not retryable
when the body isn't complete within 120 seconds, a minimum throughput of about
1 Mbit/s for a maximum-size upload. The SDK
also keeps each MCP session's last request until its next message or 30 idle
minutes, about 25 MB after a maximum-size upload. Six maximum-size uploads at
once from six sessions peaked at about 300 MB, against about 350 MB without the
cap. **256 MiB** fits the default with up to three clients that upload large
files; allow about 25 MB for each one beyond that. In Kubernetes, set
`resources.limits.memory` on the sidecar, as `examples/kubernetes/with-mcp/` does.

**`examples/kubernetes/` gains an opt-in MCP sidecar** in `with-mcp/`: a
strategic merge patch that adds this image as a second container beside
ComfyUI, reaching it over the pod's loopback, with its token from the
`comfyui-mcp` Secret and a 256Mi memory limit. `kubectl apply -f
examples/kubernetes/` deploys ComfyUI exactly as before; the example's README
says how to opt in (`kubectl create secret …`, then `kubectl patch deployment
comfyui --patch-file …`).

### Also in this image

- `USER 1000:1000` (from the `APP_UID`/`APP_GID` build args), numeric, so Kubernetes `runAsNonRoot` accepts the image
  without reading its `/etc/passwd`.
- `/licenses/NOTICE` states that comfyrelay isn't affiliated with or endorsed by
  Comfy Org, with the docs' GPL-3.0 notice. Its Corresponding Source pointer and
  the guides' URLs now name the commit the image was built from (the `GIT_SHA`
  build arg), not the last release tag.
- The SDK's own `mcp` command and its dotenv loader are removed from the image's
  venv. Neither was used; `python-dotenv` was never installed.
- `tini` is pinned to its Debian package version.

### CI

- The `mcp` image publishes from `build-mcp`, only after the `relay` job has
  probed the same commit's build against a booted `core-cpu`. A release runs
  both, and the GitHub Release waits for them.
- A new `docs-pin` job fails a pull request that touches `docker-bake.hcl` unless
  `COMFY_DOCS_SHA` is a commit on Comfy-Org/docs `main` (the compare API says
  `ahead` or `identical`).
- The install lines in the READMEs and the published `comfy-manifest` skill now
  pin `@v5.0.0`.

## 4.0.1 — 2026-09-27

### `comfyctl fetch` could pass without doing anything: typer is now `>=0.16.0`

With typer 0.12.x and click 8.2 or later, every `comfyctl fetch <verb>` printed
the version and exited 0 **without running the verb**. So
`comfyctl fetch check /nonexistent.yaml /nonexistent-lock.yaml` "passed", and a
CI step that gates on it went green. `comfyctl --version` exited 2 with
`Missing command`. typer 0.12.x doesn't cap click, and the 4.0.0 wheels asked
only for `typer>=0.12.5`, so an installer was free to pick that pair.

`comfyctl`, `comfyfetch` and `comfyrelay` now require `typer>=0.16.0`, and an
installer refuses anything older. Why 0.16.0: it's the first typer that
supports click 8.2, and 0.13.1 to 0.15.3 run the verbs but crash on every
`--help` with click 8.2 or later.

**Who was affected:** only an install that ended up with typer older than
0.16.0, because something else held typer back (a shared environment, or a
constraints file). A fresh `uv tool install` or `uvx` resolves the newest typer,
and the `fetch` image has typer 0.27.2. If you pinned typer below 0.16.0 to
install comfyctl, drop the pin.

### Fixed

- **A crash no longer prints local variables.** With typer older than 0.23,
  which the floor above still allows, a traceback showed every frame's locals,
  and those can hold `HF_TOKEN` or another credential. `comfyctl` and
  `comfyctl fetch` now turn that off explicitly, and so does `comfyctl relay`
  (see below). Raising the floor alone wouldn't cover it: typer 0.16.0 to 0.22.x
  still print locals by default.
- **A directory named `comfyrelay` on `sys.path` no longer breaks `comfyctl`.**
  With `PYTHONPATH=services` in a checkout, for example, every command failed
  with `ModuleNotFoundError: No module named 'comfyrelay.cli'`, including
  `comfyctl fetch`. The relay mount below introduced this after 4.0.0, so no
  release had it. `comfyctl` now mounts `relay` only when the `comfyrelay`
  package is installed.

### Also in this release

- **`comfyctl relay` is a hidden stub in the released wheels.** It prints why
  it isn't available and exits 2. comfyrelay isn't released yet: it runs from
  the source tree (`uv run comfyctl relay …` under `services/`), and its image
  isn't published ([#136](https://github.com/pixeloven/ComfyUI-Docker/issues/136)).
  `comfyctl --help` doesn't list it.
- The install lines in the READMEs and the published `comfy-manifest` skill now
  pin `@v4.0.1`.

## 4.0.0 — 2026-09-26

### Breaking: `comfyfetch` is now `comfyctl fetch`

`comfyctl` is one umbrella command for this repo's tooling, and each tool is a
group. The model fetcher is its first group: `comfyctl fetch` mounts comfyfetch's
own Typer app, so every verb (`build`, `resolve`, `fetch`, `check`, `facts`)
keeps its flags, its stdout, its stderr and its exit codes. Only the command
name changes. **The `comfyfetch` command is removed, with no alias**
([#130](https://github.com/pixeloven/ComfyUI-Docker/issues/130)).

**Unchanged:** the manifest and lock formats, every verb and flag, `--output
auto|plain|json`, exit codes 0/1/2, the `fetch` image's name and tags, and
running that image with appended arguments.

**To upgrade:**

1. **Rewrite each command.** `comfyfetch <verb> …` becomes `comfyctl fetch <verb> …`,
   so `comfyfetch check comfy.yaml comfy-lock.yaml` becomes
   `comfyctl fetch check comfy.yaml comfy-lock.yaml`.
2. **Change the `uvx` install line, and pin it.** The old
   `uvx --from git+https://github.com/pixeloven/ComfyUI-Docker#subdirectory=services/fetch comfyfetch …`
   becomes
   `uvx --from 'git+https://github.com/pixeloven/ComfyUI-Docker@v4.0.0#subdirectory=services/comfyctl' comfyctl fetch …`.
   An unpinned line follows `main`, which is how this rename broke the 3.x line.
   Use uv for it: `pip install` of that subdirectory ignores the workspace and
   looks `comfyfetch` up on PyPI.
3. **Install the release wheels as a pair.** A release now ships
   `comfyctl-<ver>-py3-none-any.whl` alongside `comfyfetch-<ver>-py3-none-any.whl`.
   The `comfyfetch` wheel no longer installs a command: it's the library that
   `comfyctl` pins exactly. **Neither name is registered on PyPI**, so never let an
   installer resolve `comfyfetch` from an index. Anyone could publish a package
   under that name. Name both wheels:
   `uv tool install <comfyctl wheel URL> --with <comfyfetch wheel URL>`. See
   `services/comfyctl/README.md`.
4. **The fetch image's entrypoint is now `comfyctl fetch fetch`**, where it was
   `comfyfetch fetch`. Arguments you append still mean what they did before
   (such as `/lock.yaml /app --apply`): a Kubernetes Job's `args:`, a Compose
   `command:`, or trailing `docker run` arguments. The example Compose files
   need no change. **An override that names the old binary breaks:**
   - Kubernetes `command: ["comfyfetch"]` becomes `command: ["comfyctl", "fetch"]`.
   - Compose `entrypoint: ["comfyfetch"]` becomes `entrypoint: ["comfyctl", "fetch"]`.
     In Compose, `command:` is the appended arguments, so it keeps working.
   - `docker run --entrypoint comfyfetch <image> <verb> …` becomes
     `docker run --entrypoint comfyctl <image> fetch <verb> …`.
5. **Shell completion moved.** Run `comfyctl --install-completion`, and remove the
   old `comfyfetch` completion from your shell's startup file, because it names a
   command that no longer exists.
6. **Contributors:** `services/` is now a uv workspace, with `services/fetch`
   and `services/comfyctl` as members and one lock at `services/uv.lock` (moved
   from `services/fetch/uv.lock`). Run `cd services && uv run --locked pytest -q`.

Sidecar files that `facts` writes still open with
`# GENERATED by comfyfetch facts`, so existing sidecars don't show a diff.

### Added

- **`comfyctl`**, the umbrella CLI (`services/comfyctl`). Every group shares one
  set of conventions: `--output auto|plain|json`, the result on stdout with
  progress on stderr, and exits 0 (done), 1 (a real failure) and 2 (a bad
  request). The output flag goes on the verb (`comfyctl fetch check … -o json`),
  and a test asserts every verb takes it. `comfyctl relay`
  follows in [#131](https://github.com/pixeloven/ComfyUI-Docker/issues/131).
- **CI checks more version files on every push**:
  `services/comfyctl/pyproject.toml` and its `comfyfetch==` pin. uv doesn't
  hold a workspace member to that pin, so without the check a partial bump
  would lock cleanly and ship two wheels that refuse to install together.
  `uv lock --check` gates every publishing job, so a lock that disagrees with
  either `pyproject.toml` fails instead of being silently rewritten.

### Fixed

- **`python -m comfyfetch.cli build` and `facts`** answered "No such command".
  The `__main__` guard ran the app before those two verbs were registered.
- **The fetch image build no longer hides a failed `pip install`.** A trailing
  `|| true` in the install step applied to the whole `&&` chain, so a broken
  install could build green. The probe step would usually still catch it.

## 3.0.0 — 2026-09-25

### Breaking: the `mcp` image is now a hardened artokun/comfyui-mcp

`ghcr.io/pixeloven/comfyui/mcp` keeps its name, its port (`9000`), its path
(`/mcp`) and `COMFYUI_URL`, but the server inside is new, and it **requires a
token**. It packages [artokun/comfyui-mcp](https://github.com/artokun/comfyui-mcp)
`0.52.203` from npm, pinned with its whole dependency tree by
`services/mcp/package-lock.json`, on a digest-pinned `node:22-slim`. It replaces
joenorton/comfyui-mcp-server, which couldn't run an arbitrary workflow, inspect
nodes or install anything, and served an unauthenticated endpoint.

It was the only server that passed all four tasks of the Phase 1 evaluation
(build and run a workflow, install a pinned node pack and use it, answer
questions about the live node set, report a real validation error) against a
containerized ComfyUI ([#102](https://github.com/pixeloven/ComfyUI-Docker/issues/102)).
It's the interim default. A first-party server, planned in
[#103](https://github.com/pixeloven/ComfyUI-Docker/issues/103), is meant to
replace it in a later major version.

**Unchanged:** the image name, port `9000`, the `/mcp` path, and `COMFYUI_URL`.

**To upgrade:**

1. **Set `COMFYUI_MCP_HTTP_TOKEN`** to a long random secret, such as
   `openssl rand -hex 32`, from your secret store. Without it the container exits
   1 at start with `Refusing to start: HTTP MCP transport bound on non-loopback
   host 0.0.0.0 WITHOUT an auth token`.
2. **Send the token from every client**, as `Authorization: Bearer <token>` or
   `X-API-Key: <token>`. For Claude Code: `claude mcp add --transport http comfyui
   http://<host>:9000/mcp --header "Authorization: Bearer <token>"`. A request
   without it gets `401`.
3. **Expect sessions.** The endpoint follows MCP's session-based streamable HTTP:
   a client sends `initialize` first and then the `mcp-session-id` it gets back on
   every request. MCP clients do this themselves, but a hand-written client that
   sent bare requests will get `400`. Sessions live in the server's memory, so
   more than one replica needs sticky sessions, and a restart ends them.
4. **Update anything that names a tool.** The tool names are all different, for
   example `get_system_stats`, `create_workflow`, `enqueue_workflow`,
   `install_custom_node` and `restart_comfyui`. Prompts, allow lists and scripts
   written for the old server's tools won't find them. Tool names follow the
   upstream pin from now on.
5. **Move saved workflows.** A `/app/workflows` mount is ignored. Saved workflows
   now live in `COMFYUI_WORKFLOWS_DIR` (default `/app/.comfyui-mcp/workflows`), and
   each JSON file there becomes a tool.
6. **Drop the old server's variables.** These now do nothing:
   `COMFY_MCP_WORKFLOW_DIR`, `COMFY_MCP_DEFAULT_IMAGE_MODEL`,
   `COMFY_MCP_DEFAULT_AUDIO_MODEL`, `COMFY_MCP_DEFAULT_VIDEO_MODEL`,
   `COMFY_MCP_ASSET_TTL_HOURS` and `COMFYUI_OUTPUT_ROOT`.
7. **Keep ComfyUI-Manager on** (`COMFY_ENABLE_MANAGER=true`, the default) if agents
   should restart ComfyUI: the server restarts it through Manager's reboot
   endpoint.

What the image sets, so a deployment can't forget it (the
[README](services/mcp/README.md) explains each):

- A token is required. The server binds `0.0.0.0` and refuses to start without one.
- The update check at startup is off (`COMFYUI_MCP_AUTO_UPDATE_DISABLE=1`).
  Upstream otherwise installs `comfyui-mcp@latest` over itself. The tool that can
  still update it on request, `install_comfyui`, is denied, and the install is
  owned by root.
- The server's dotenv is off (`COMFYUI_MCP_ENV_FILE=/dev/null`). Upstream loads
  `~/.comfyui-mcp/.env` at every start, and one of its own tools can write that
  file, so an agent could otherwise plant settings such as `NODE_OPTIONS` that
  apply after a restart. Pass settings as real environment variables.
- Panel auto-install is off (`COMFYUI_MCP_PANEL_AUTOINSTALL=0`). Upstream otherwise
  installs its own custom node into ComfyUI.
- `runpod*`, `train_*`, `report_issue`, `apps` and `install_comfyui` are denied
  (`COMFYUI_MCP_TOOL_DENY`). Those spend money, need Docker, publish to the
  author's services, or modify the server itself. The other 33 tools stay.
- ComfyUI is always treated as remote (`COMFYUI_MCP_FORCE_REMOTE=1`), so
  `restart_comfyui` goes through Manager's reboot endpoint with no shell command.
- It runs under any UID, with `HOME=/app` writable by all, and under a read-only
  root filesystem with a tmpfs at `/app` and `/tmp`.
- `tini` is PID 1, so `docker stop` and a pod's `SIGTERM` stop the server at once.
- The build installs the lock with `npm ci --ignore-scripts`, and fails unless
  `package.json` pins an exact version. It drops the bundled Claude Code and Codex
  binaries, which only the denied and orchestrator paths use: the image is 643 MB.
  A build-time probe checks that the server refuses to start without a token,
  answers an MCP `initialize` with one, and lists none of the denied tools.

Known limits:

- **Node installs need Manager to accept them.** Manager refuses installs over HTTP
  when ComfyUI listens on all interfaces, which is how our images start it. Until
  [#125](https://github.com/pixeloven/ComfyUI-Docker/issues/125) decides the image
  side, `install_custom_node` works only when ComfyUI listens on loopback and shares
  the MCP container's network, or when Manager's security config allows it.
- **ComfyUI still has no authentication.** The token protects the MCP server, not
  ComfyUI's port.
- **`upload_image` can send outputs to any URL.** Its `action:"output"` can `PUT` to
  an address the agent names, with no guard against internal addresses. Restrict
  the container's outbound network.
- **Don't set `COMFYUI_PATH` or mount ComfyUI's volumes** into this container; the
  file-writing tools would then act on files ComfyUI runs.

`services/mcp/constraints.txt` and the `sed` patch to upstream's `server.py` are
gone, with the Python server they existed for.

## 2.4.2 — 2026-09-25

### Any `PUID` and `PGID` work when the container starts as root

The image has a user and group named `comfy` as 1000:1000. When `PUID` or
`PGID` named an ID the image did not have, the entrypoint tried to create a
second `comfy`, which failed, and the container exited at start. That broke the
`PUID=3000 PGID=3000` example in the running guide, and NAS IDs such as
1026:100, where the group exists and the user doesn't.

A user or group that has to be created is now named for its ID, such as
`comfy-3000`, with home `/app`. An ID the image already has is reused as before,
including that user's home directory.

### Hardening

Defense in depth. Nothing you configure changes, except:

- The entrypoint moved from `/app/entrypoint.sh` to `/usr/local/bin/entrypoint.sh`,
  owned by root. It is still the image's `ENTRYPOINT`, so only a deployment that
  names the old path explicitly (an `--entrypoint` or a Kubernetes `command:`)
  needs to change.

Also in this release:

- The core image drops setuid and setgid bits, which nothing in the image needs,
  and the `core` and `complete` builds fail if one comes back or if any file
  carries capabilities.
- The entrypoint's setup steps were hardened.
- Every example runs `comfyui` and `fetch` with `no-new-privileges:true`.

### Note: building `dockerfile.comfy.core` needs `COMFYUI_VERSION`

Not new in this release, but missing from the 2.4.1 notes: since #109 the
Dockerfile has no default `COMFYUI_VERSION`, and a build without one stops with
`COMFYUI_VERSION is required`. Build through `docker buildx bake`, which sets
the pin, or pass `--build-arg COMFYUI_VERSION=<ref>`.

## 2.4.1 — 2026-09-24

### `mcp` starts again: the MCP SDK is held below 2

`ghcr.io/pixeloven/comfyui/mcp` crashed on start with `ModuleNotFoundError: No
module named 'mcp.server.fastmcp'`. Upstream `joenorton/comfyui-mcp-server`
v1.1.1 asks only for `mcp>=0.9.0`, so every build took the newest SDK. mcp 2.x
removed `mcp.server.fastmcp`, which upstream imports. The pin on upstream
(`MCP_VERSION`) held, but its dependency drifted underneath it
([joenorton/comfyui-mcp-server#18](https://github.com/joenorton/comfyui-mcp-server/issues/18)).

`services/mcp/constraints.txt` now holds the SDK to `mcp>=1.8.0,<2`. 1.8.0 is
the first release with the `streamable-http` transport that upstream serves. The
image also imports `FastMCP` at build time, so the next drift fails the build
rather than the container. Nothing else in the release changed.

## 2.4.0 — 2026-09-21

### The release procedure, written down where it is followed

`VERSIONING.md` said `git tag && git push --tags` and stopped there, which
reads as though the Release object is incidental. It is not: the tag is the
trigger and **CI creates the Release**, attaching the attested wheel,
`SHA256SUMS` and `IMAGE-DIGESTS.txt`.

Creating the Release by hand with `gh release create` looks equivalent and
isn't. CI refuses to write into one that already exists — *"releases are
immutable"* — so the release job fails *after* every image has published. The
version ends up correct everywhere and the Release page empty. v2.1.0, v2.2.0
and v2.3.0 all have this shape; v2.0.0 and v1.4.0 show what it should look
like.

Those three are not backfilled on purpose. The wheel carries a provenance
attestation bound to the workflow run, so a hand-uploaded wheel would look
official and carry none. A missing asset is honest; an unattested one is not.

This release exists to cut one correctly, and to leave the reason in the file
someone reads before releasing.

## 2.3.0 — 2026-09-21

### `COMFYUI_VERSION` → v0.37.0, three releases in one step

The pin had been at v0.34.0 (2026-08-26) while upstream shipped v0.35.0,
v0.36.0 and v0.37.0. Nothing was wrong with the pin — it is deliberate and
reviewable by design — but nothing had reviewed it, so the release images were
five weeks behind what the nightly was proving daily.

**v0.37.0 is the first tagged release containing Qwen-Image-2.1.** Support
merged as `6bfaacc6` on 2026-09-19, four days after v0.36.0 was cut; the tag
is 8 commits past it. A consumer on a release image could not run that model
at all, which is why `*-nightly` existed — and this bump is what lets them
stop using it.

Everything else follows from the upstream jump and is theirs, not ours: the
0.34→0.37 asset-catalog migration rebuilds `comfyui.db` from scratch and keeps
the old one as `comfyui.db.bkp`. Expected on a ComfyUI upgrade of this size.

## 2.2.0 — 2026-09-20

### A nightly channel, because day-zero support never lives in a release

ComfyUI merges day-zero model support to master and tags a release up to a week
later. Qwen-Image-2.1 was open-weighted on 2026-09-20; its support landed in
`6bfaacc6` on 09-19, after v0.36.0 was cut on 09-15. Nothing here could build
it: the weekly rebuild resolved upstream's latest **release**, so a
release-following channel is structurally incapable of being day-zero.

**`*-nightly` is new** — built 02:00 UTC daily from upstream master, and never
moving `*-latest`. `workflow_dispatch` takes a `ref` (branch, tag or commit), so
a specific upstream commit can be built on demand. Every runtime is covered, as
the weekly was: cuda, cuda-arch, cpu, rocm, xpu.

**The weekly survives as a cache policy, not a workflow.** Sundays (and
`-f weekly=true`) bypass cache entirely, because the base image, apt and the
torch install sit BELOW the ComfyUI clone: a nightly busts the clone layer and
reuses everything under it, so a base-image fix would otherwise never land
however many nightlies ran. Same ref, same tags, same jobs — one channel.

One `context` job resolves the upstream commit and every build job consumes it,
so a run cannot build two runtimes from different commits. The weekly resolved
independently per job, which could.

**`COMFYUI_VERSION` now accepts a commit SHA.** The clone was
`git clone --depth 1 --branch "$COMFYUI_VERSION"`, and `--branch` cannot express
a commit — so the pin could not name the thing worth building. It is now an
explicit `fetch --depth 1` of the ref, still one round trip, and the nightly
passes a RESOLVED commit rather than a moving ref: any nightly can be rebuilt.

**The `cuda-v<upstream>` tag family is deleted.** It was a second identity for
an artifact that already has one, and the weekly cron was its author — so an
unreviewed job owned the release-image line, publishing `cuda-v0.36.0` while a
reviewed release published `cuda-2.0.0` containing v0.34.0. A consumer pinning
our version got an older ComfyUI than one pinning `latest`. What is inside is
stated once now, by `org.opencontainers.image.version`, which is equally true
for a commit.

Three publishing paths remain, each answering one question: `cuda-<sha8>` (a
build of our main, moves `cuda-latest`), `cuda-<semver>` (released), and
`cuda-nightly` (upstream master).

**Consumers pinning `cuda-v0.36.0` or similar must repin.** Existing tags are
not deleted, but no new ones appear. Pin `cuda-<semver>` for stability or
`cuda-nightly` to follow upstream — and pin by digest either way.

## 2.1.0 — 2026-09-20

### The skills reached Claude Code only, and said otherwise

`skills/` shipped as a plugin whose manifest Claude Code alone could read.
`skills/README.md` documented a pi install that has never worked, and Codex was
not addressed at all. Every failure was silent: the install succeeds, the skill
is absent, and only the harness the author develops on stays green.

Three keys, one per harness, all now present:

* `.claude-plugin/plugin.json` gains `"skills": "./skills"`. Claude Code infers
  `skills/` by convention and so was unaffected; Codex's manifest path does not
  infer it and installed **zero** skills.
* `package.json` is new, carrying `"pi": { "skills": ["./skills"] }`. pi reads no
  other manifest, so the documented `packages: ["git:github.com/…"]` entry cloned
  the repo and loaded nothing. The README also pinned `v0.1.0`, eight releases
  stale.
* `skills/README.md` now states which file each harness reads, what breaks
  without it, and the per-harness command that shows what a RUNNING harness
  actually loaded — the tree looked correct throughout.

Still outstanding, in `pixeloven/marketplace`: this repo has no catalogue entry,
so `codex plugin add comfyui-docker@pixeloven` cannot resolve until one is added.
That is a change to a different repository.

## 2.0.1 — 2026-09-20

### `resolve` trusted a git sha1 as a sha256 for every non-LFS file

HuggingFace serves LFS objects and plain git objects from the same URL, and
only the LFS ones carry a content sha256 in `x-linked-etag`. A file under the
LFS threshold — `config.json`, `tokenizer.json` — answers with the **git blob
sha1** instead: `sha1(b"blob <len>\\0" + content)`, 40 hex wide, and not a hash
of the content alone. `_hf` recorded it under `type: SHA256` regardless.

Nothing caught it because the consumer store was pure-LFS. It surfaced the
first time a manifest needed a model DIRECTORY rather than a single weights
file (a Florence-2 captioning model: safetensors + tokenizer + config). The
lock resolved clean, `check` passed, and then `fetch` refused four of six
files with `sha256 mismatch` — correctly, since it hashes what it downloaded
and a sha1 cannot match.

The failure shape is worse than a plain error: the weights verify and land, so
the directory EXISTS but is incomplete. Custom nodes that guard their own
download with `if not os.path.exists(model_path)` then skip it and fail at load
on the missing tokenizer.

`resolve` now checks the etag's width and falls back to downloading and hashing
when it is not 64 hex. The LFS path stays a single HEAD — re-hashing those would
turn a resolve into a full fetch of the store — and the files this fires for are
the small ones by definition.

Locks resolved before this contain sha1s for their non-LFS entries and must be
re-resolved; `fetch` was already refusing them, so nothing was materialised
against a wrong hash.

## 2.0.0 — 2026-09-14

**MAJOR: `check` now validates the manifest format, and a manifest that passed
on 1.4.0 can fail on 2.0.0.** `VERSIONING.md` is explicit — *"a break in the
lock or manifest format … is not a patch however small the diff looks"* — and
this is exactly that. A real consumer's manifest goes from passing to 43 errors
until three key names gain an `x-` prefix.

Closes #67.

### `check` owns the definition of a valid manifest

The schemas ship as **package data**. Until now a consumer wanting schema
validation ran `check-jsonschema` against a path inside a checkout of this repo
— the only reason some of them kept one. **The root `schemas/` directory is
deleted**: two files with the same `$id` and CI validating the stale one is
worse than no schema check.

Format is validated **before** consistency. A manifest with `instal:` for
`install:` is perfectly consistent with a lock that therefore contains nothing,
so checking agreement first reports a confusing symptom of a plain typo.

### Extensions are named, not allowed

`additionalProperties: false` is what makes a typo an error, so it stays, and
`^x-` keys are permitted alongside it at file and group level — the convention
OpenAPI settled on. **This is the breaking part**: a consumer carrying its own
keys must prefix them.

### `capabilities:` is part of the format

It was absent from the schema entirely, so it passed *by accident* — the top
level simply wasn't closed. Both are fixed. Two offline semantic checks come
with it:

- a capability naming a profile that doesn't exist
- a capability requiring a `type:` **none of its own profiles resolve**

The second is scoped per-capability, not manifest-wide. Collecting every type
in the manifest makes the check nearly vacuous: a capability whose profiles
resolve only upscalers would satisfy `requires: [diffusion_models]` because
some unrelated lineage declares one.

### `check --parent`

Asserts a derived lock is a **verbatim subset** of its source. `--from-lock`
selects rather than re-resolves, so no hash in a profile lock can legitimately
differ. Resolving each profile independently lets locks made minutes apart pin
different upstream commits, and nothing downstream notices — each lock is
internally consistent and each passes `check`.

Subset is tested by **membership**, not by keying on the `model` filename: lock
identity is the install path, and the same basename legitimately appears more
than once. One real lock already carries two `qwen_3_4b.safetensors` from
different repos — one file shared by two lineages, declared by each so either
resolves alone.

### `fetch` validates its lock too

Asked for in #67 and sharper there than in `check`: **fetch writes.** A
malformed lock puts files in the wrong place, or none at all, after the network
has already been used.

### Machine output carries the reason

`Out.problem` is a deliberate no-op under `--output json`, so the new failure
paths initially exited 1 with **zero bytes on either stream** — a machine
consumer got a failure with no reason attached. Every failure path now emits
the same `{"ok": false, "problems": [...]}` shape as the success path.

**PyPI is deliberately absent.** #67 proposed it; the issue's own resolution
says skip it, and `VERSIONING.md` codifies the release-attached wheel.

### The verification core is tested offline, and three dead CLIs are gone

Almost every `fetch` test was `@pytest.mark.network`, which CI deselects — so
the code deciding whether bytes on disk are trustworthy ran in one executed
test. Deleting the present-file hash comparison, the `.fetch-tmp` cleanup on
mismatch, or the extra-install-paths copy each left the suite green. 15 offline
tests via respx now kill all three, and `check --profile` — previously untested
outright — is covered. Offline coverage 72% → 80%; `fetch.py` 43% → 85%.

Also removes `fetch.main`, `check.main` and resolve's leftover imports: three
orphaned `comfy-fetch` / `comfy-check-lock` / `comfy-resolve` argparse CLIs with
no `console_scripts` entry and no caller, left behind by the Typer port. **No
user-visible change** — nothing could invoke them — but they were a second,
divergent definition of the same interface, `check`'s copy using different exit
codes. That is the shape every recent defect here has had.

## 1.4.0 — 2026-09-14

**`comfyfetch facts --headers`** — supply safetensors headers as JSON instead of
reading them from a store.

`facts` needs two inputs that are not always on the same machine. In a
Kubernetes deployment the model store lives inside the cluster, on a
node-pinned volume, while the lineage sources live in a git checkout outside
it — so `--store` alone makes the verb unusable in exactly the deployment it
was written for. Extracting headers is a separable step, so it is now separate:

```sh
# inside the cluster
kubectl exec <pod> -- python3 -c '...' > headers.json
# outside it, where the sources are
comfyfetch facts models/ comfy-lock.yaml --headers headers.json
```

`--store` and `--headers` are mutually exclusive: two sources for one input is
a wrong request (exit 2), not something to merge.

## 1.3.0 — 2026-09-14

**`comfyfetch facts`** — measure what a model IS, versus what its filename
claims.

Reads the trainer's metadata out of safetensors headers and resolves each file
against Civitai **by content hash**, writing a `<lineage>.facts.yaml` sidecar.
Auditing a real 124-file SDXL store this way found 2 mislabelled models, 3 LoRAs
trained on bases that were not present, and 33 trigger words that existed
nowhere — without which a style LoRA loads, consumes VRAM and does nothing.

Three sources, in decreasing authority: `ss_sd_model_hash` / `ss_sd_model_name`
from the file itself → Civitai by content hash → Civitai by declared source id.

### Two traps the code exists to avoid

- **Never use `ss_base_model_version` for lineage.** It reports
  `sdxl_base_v1-0` for essentially every SDXL file — the *architecture*, not
  the finetune. Taking it for lineage mislabels a whole store at once.
- **Never infer lineage from the install path.** It records where a file was
  *filed* — wrong for 2 of 48 LoRAs and 1 of 16 checkpoints. `describe()` takes
  no path parameter, so the mistake cannot be made here, and a test asserts
  that signature.

### A correction to earlier documentation

Previous notes on this tooling claimed Civitai needs a bearer token **and** a
non-default User-Agent. It does **not** need the token for public by-hash
lookups: the 403 is a block on the literal `Python-urllib/3.12`, and every
other UA tried — including a lowercased one — returns 200 without credentials.
That block silently failed 38 of 106 lookups and was misdiagnosed as auth,
which is worse than leaving it unexplained. `--token` is optional. Whether a
token unlocks gated versions is **untested and not asserted**.

### Reproducibility is a property of the interface

`generated` and the attribution line are **parameters**, not ambient facts, so
a sidecar can be diffed against its committed form. A generator rename must not
read as the facts having changed.

### Verification

Byte-identical against a committed sidecar from a real store, with every
network response replayed from a recorded corpus — so the suite is offline and
deterministic, which matters here because the sidecars carry live Civitai
fields that uploaders edit.

The diff also **surfaced a real gap**: the original took a hand-built
name→sha map, and whatever was omitted from it was silently never looked up.
One file was. Taking the hashes from the lock instead is why the interface is
`(sources, lock)`, and a test asserts the file that was missed is now found.

## 1.2.0 — 2026-09-13

**httpx replaces the hand-rolled urllib transport**, and the test dependencies
this project needs are now declared.

`comfyfetch/http.py` was 86 lines of `urllib` whose centrepiece was a custom
redirect handler. That handler existed to strip `Authorization` on a cross-host
redirect — because HuggingFace answers `/resolve/` with a 302 to `*.cdn.hf.co`
and urllib forwards every header across a redirect, including that one.
**httpx does it natively.**

A third problem stops being possible. Civitai returns **403 for the literal
`Python-urllib/3.12`** and 200 for every other User-Agent tried, including a
lowercased one. That block silently failed 38 of 106 lookups in a downstream
audit and was misdiagnosed as "needs a bearer token" — a wrong explanation of
a real symptom, which is worse than none. A client that does not send the
stdlib default cannot reproduce it. Verified live after the change: Civitai
returns 200 with no token and an explicit `comfyfetch/<version>` UA.

**Both behaviours this module is correct about are now tested**, and neither
was before — `respx` makes them testable without a network:

- `Authorization` is stripped on a cross-origin redirect and **survives** a
  same-origin one
- `head_headers` reads the **first hop only**. `x-linked-etag` is the file's
  sha256 there and nowhere else; following the redirect returns the CDN's Xet
  content-address, a different and equally plausible-looking 64-hex value.
  Four wrong hashes were produced that way before someone downloaded a file
  and hashed it.

### Also

- `pytest` and `respx` are declared in a `dev` dependency group. A project with
  73 tests required `uv run --with pytest --with respx` to run them, which is a
  step that gets typed wrong or skipped. **`uv run pytest` now works.**
- Two `except urllib.error.HTTPError` sites became `httpx.HTTPStatusError`.
  This was caught by the existing suite, not by reading — a resolve failure
  must be *reported* per-source, and an unhandled exception aborts the run
  instead.

No behaviour change for callers: `request()` still returns a streaming,
context-managed file-like object supporting `read(n)` and `json.load()`.
Verified byte-identical `build` output against a real 68-group manifest, and
the HF first-hop etag against the live endpoint.

## 1.1.1 — 2026-09-13

**A group and a profile may no longer share a name.**

comfyfetch resolves both out of one namespace, and `expand()` tests
`member in known` before `member in profiles` — so the group always wins. A
profile named after a group silently resolved the **group**, at every level,
and the resulting lock was self-consistent, correctly hashed and passed
`check`, because all of `resolve`, `--from-lock` and `check --profile` go
through that same function.

Observed downstream before this refusal existed: one profile resolved **2 files
instead of 13**, another **3 instead of 15**. No error either time; the only
symptom was a file count nobody was watching.

Refused in three places, because one is not enough:

- `expand()` — covers `resolve --profile`, `--from-lock` and `check --profile`
- `validate_all()` — as a **pre-check**, so one defect is reported once rather
  than once per profile
- `build.render()` — load-bearing rather than belt-and-braces: **`resolve`
  without `--profile` never calls `expand()` at all**, so refusing at assembly
  time is what stops a colliding manifest reaching disk

**This tightens previously-accepted input**, which `VERSIONING.md` would
normally make a MAJOR change. Shipped as a patch deliberately: the schema never
defined what a name meaning two things should do, so no documented behaviour
changes — only silently-wrong behaviour becomes an error. Exit code **2**, the
existing "the request itself was wrong" code.

Verified against a real 68-group manifest: byte-identical output, and 0
collisions there, in this repo's own manifest, and across all test fixtures.

## 1.1.0 — 2026-09-13

**`comfyfetch build`** — assemble a manifest from per-lineage source files.

A single `comfy.yaml` does not scale. Past a few hundred lines every model
family conflicts with every other on edit, and there is no way to ship one
family without the rest. `build` assembles it from one file per lineage under a
directory the caller lays out:

```sh
comfyfetch build models/ -O comfy.yaml
comfyfetch build models/ -O comfy.yaml --check     # offline; what CI runs
```

`--check` exists because the manifest stays **committed**: a build step between
`git clone` and `comfyfetch check` is a step that gets skipped, and a stale
manifest resolves the *wrong models* while every other gate stays green.

Each source file may carry a **`summary:`** — the judgement a reader needs and
a file list cannot express ("two generations, NOT interchangeable"; "we ship
fp8 where the tutorial ships bf16, measured, identical adherence at half the
size"). `build` re-attaches it above that lineage's first group so it reaches
the artifact rather than staying in a file nobody reads. That is the whole
reason `build` is not `cat`.

Extracted from a real store of 68 groups across 13 lineages and verified
against it: the verb reproduces that store's committed manifest
byte-identically. Duplicate group names are fatal rather than last-wins — two
lineages declaring one group is an editing accident, and silently keeping one
drops models nobody asked to drop.

The extraction found a defect in the original implementation: the summary match
looked for `- name: ` at column 0 while the yamllint indent fix emits
`  - name: `, so it fired on nothing and every summary was dropped, silently,
with no error in either direction.

## 1.0.0 — 2026-09-04

**One release for everything.** Previously the repo published two independent
lines, and a `comfyfetch/v*` tag released only the CLI. Neither entry on the
releases page described the repo, and GitHub marked whichever shipped last as
"Latest" — so `comfyfetch 0.2.0` appeared to supersede `ComfyUI images 0.1.0`.
They were unrelated axes, and no consumer could be expected to work that out.

A `v1.2.3` tag now builds and publishes everything from one commit, in one
release: image digests, the `comfyfetch` wheel with its checksum and build
provenance, and the skills plugin.

- The version lives in `VERSION`. `pyproject.toml` and `.claude-plugin/plugin.json`
  must state the same number, checked on every push rather than at release time.
- `comfyfetch` is versioned with the repo. Its version no longer says "what
  changed in the CLI" — this changelog does. Install it from the release:
  `uv tool install <release-url>/comfyfetch-1.0.0-py3-none-any.whl`.
- A release builds every image rather than reusing digests, so everything in a
  release provably comes from the tagged commit.

### Before 1.0.0

Two release lines existed. `v0.1.0` published the images; `comfyfetch/v0.2.0`
published the CLI. Both remain, and their artifacts stay valid — the wheel and
its attestation still verify. Nothing supersedes them; they simply describe less
than a release does now.

## 0.1.0 — 2026-09-03

First versioned release. The images have been in use for some time; what is new
is that a consumer can now name a version rather than a commit sha.

- `runtime`, `core` and `complete` for CUDA, CPU, ROCm and XPU, plus
  architecture-specific `complete` variants (sm80, sm86, sm89, sm90, sm120)
  carrying SageAttention wheels built for the matching ABI.
- `mcp` — the ComfyUI MCP bridge.
- Compose examples under `examples/`, including the model-fetch profile.
- The `comfyui-docker` skills plugin (`skills/comfy-manifest`), installable on
  Claude Code and pi. Its version tracks this line.

## comfyfetch, before it shared this version

Kept so the CLI's own history is not lost to the consolidation.

### comfyfetch 0.2.0 — 2026-09-03

- `fetch` reports per-file progress on stderr. A 25 GB fetch that printed
  nothing until it finished was indistinguishable from a hung job, which is
  exactly how the first real in-cluster run looked. Progress stays on stderr so
  `fetch | grep` and `--output json` are unaffected.

### comfyfetch 0.1.0 — never published

Superseded by 0.2.0 before any tag was cut, so no `comfyfetch/v0.1.0` exists and
none will. The entry stays because the work below is what 0.2.0 first shipped.

The tooling itself was already in use: Harmony resolves and verifies 161 model
files with it.

- `comfyfetch resolve` — manifest to lock, pinning moving refs to commits.
  Sources: `hf:`, `gh:`, `civitai:` and direct URLs. `--from-lock` derives a
  profile's lock from a parent so every profile pins identical commits.
- `comfyfetch fetch` — lock to disk, verifying every file against its sha256.
  Refuses an entry with no hash rather than fetching it unverified.
- `comfyfetch check` — manifest and lock agree, offline.
- Host-keyed credentials from an `auth` map of `${ENV_VAR}` references; the
  schema rejects literals so a token cannot be committed.
- Credentials are stripped on a cross-origin redirect, matching curl. HuggingFace
  redirects `/resolve/` to a different host, so this is what keeps an account
  token off the CDN.
