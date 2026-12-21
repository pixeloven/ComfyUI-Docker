---
name: comfyui-docker-conventions
description: ComfyUI-Docker's repository facts and project invariants — bake targets and profiles, image tag model, CUDA/torch/SageAttention coupling, data volumes, entrypoint UID contract, container standards, dependency rules, verification commands. Load before editing a Dockerfile, docker-bake.hcl, entrypoint/startup, an example compose file, or the Python tooling under services/ (comfyctl and its fetch group, comfyrelay).
---

# ComfyUI-Docker conventions

Facts here were checked against the files named beside them. When a file and
this skill disagree, the file is right, so fix the skill in the same change.

## Repository map

| Path | What it is |
|---|---|
| `docker-bake.hcl` | Every image target and group. Pins `COMFYUI_VERSION`, `COMFY_DOCS_SHA` (the `mcp` image's docs index) and the SageAttention wheels, and passes `GIT_SHA` to the `mcp` build. |
| `services/runtime/` | Base images: `dockerfile.cuda.runtime` (`mirror.gcr.io/nvidia/cuda:13.0.2-base-ubuntu24.04`) and `dockerfile.cpu.runtime` (`mirror.gcr.io/library/ubuntu:24.04`, used for cpu, **rocm and xpu**) |
| `services/comfy/core/` | `dockerfile.comfy.core` (a builder stage, then the `core` stage), `entrypoint.sh`, `startup.sh` |
| `services/comfy/complete/` | `dockerfile.comfy.cuda.complete`, built `FROM core`, and `extra-requirements.txt` |
| `services/pyproject.toml`, `services/uv.lock` | The uv workspace: a virtual root (it publishes nothing) whose members are `comfyctl` and `comfyrelay`, with one lock. `uv run pytest -q` from `services/` runs every member's tests. |
| `services/comfyrelay/` | `comfyrelay`, the first-party MCP sidecar (#103), mounted as `comfyctl relay` (`serve`, `probe`, `docs build`) only when installed: comfyctl doesn't depend on it. SDK `mcp==2.2.0` (`MCPServer`), pinned exactly. It is the `mcp` image since 5.0.0 (#136): bake target `mcp`, `dockerfile.comfy.relay`, context `services/`, installed from `uv.lock`, on a digest-pinned `python:3.13-slim` with `tini` (apt-pinned) as PID 1, `USER 1000:1000`, any UID, `:9000/mcp`. The SDK's own `mcp` CLI is removed from its venv. The image builds the docs index for `docs_search` in a `docs` stage (#134): Comfy-Org/docs at the `COMFY_DOCS_SHA` bake pin, fetched with git, plus the guides in `skills/comfyui-workflows/`, which arrive as the `skills` named context. The image ships the index, the markdown it indexed, `/licenses/NOTICE` (non-affiliation statement included) and the GPL-3.0 text, and is labelled `MIT AND GPL-3.0`. The NOTICE and the guides' URLs name the `GIT_SHA` build arg (CI passes `github.sha`; without it, the tag `v<VERSION>`). The server refuses a token under 32 characters, and admits at most `COMFYUI_MCP_MAX_LARGE_REQUESTS` (default 2) request bodies over 1 MiB at once. There is no comfyrelay wheel: the release builds only the comfyctl wheel. CI's `relay` job probes the image against a booted core-cpu with `tests/relay/run.sh`, and `build-mcp` publishes it only after that passes. |
| `services/comfyctl/` | `comfyctl`, the umbrella CLI and the one wheel a release ships. `comfyctl/fetch/` is the `fetch` group (verbs `resolve`, `fetch`, `check`, `build`, `facts`) with its bundled JSON schemas, mounted from its own Typer app; it was the separate `comfyfetch` package (`services/fetch/`) until 6.0.0 absorbed it (#197). `FETCH.md` documents it. Its README states the conventions every group shares: `--output auto\|plain\|json`, the result on stdout, and exits 0/1/2. `dockerfile.comfy.ctl` is the `comfyctl` image (bake target `comfyctl`, context `services/`, installed from `uv.lock`, `python:3.13-alpine`, `USER 1000`, entrypoint `comfyctl`), which replaced the `fetch` image. It carries the model catalog at `/catalog/`, copied from the bake's `catalog` named context (the repo root, narrowed by the root `.dockerignore` allowlist), and its build runs `fetch check` on the manifest, the full lock and every profile lock. |
| `models/`, `comfy.yaml`, `comfy-lock.yaml`, `locks/`, `tests/catalog/` | The catalog source (`models/<family>/<lineage>.yaml`, plus `profiles.yaml`, `capabilities.yaml`, `_meta.yaml`), from which `comfy.yaml` is generated (`comfyctl fetch build models/ -O comfy.yaml --header models/header.txt`); the generated lock (resolution); and the derived profile locks, one per profile (`locks/<profile>.yaml`: the starter `preview`, `image`, `image-fast`, `everything` and one per family set). It holds only the references to official ComfyUI template models (`x-origin.kind: native`) and is the public half of a private catalog (three default-set files, the Real-ESRGAN upscaler and the two TAESD decoders, are the only entries without an `x-origin`; the four default-set files that are official-template models keep the singular lock labels `diffusion_model`, `text_encoder`, `lora`), so `tests/catalog/gate.py` (`make catalog-gate`) fails anything else. `comfy.yaml`, `comfy-lock.yaml` and `locks/` are baked into the `comfyctl` image at `/catalog/` |
| `examples/{core-gpu,complete-gpu,core-cpu,core-amd,core-intel}/` | One standalone Compose deployment per profile, each with `.env.example` and `extra_model_paths.yaml` |
| `examples/kubernetes/` | A generic Kubernetes deployment of `core:cpu-latest` (Deployment running as 1000:1000, seven PVCs, a ClusterIP Service), plus `with-mcp/`: an opt-in strategic-merge patch that adds the `mcp` sidecar, and a placeholder Secret for its token, and `with-models/`: an opt-in patch that adds an init container fetching a profile from the `comfyctl` image's `/catalog/`. `kubectl apply -f examples/kubernetes/` doesn't apply either |
| `charts/comfyui/` | The Helm chart: the same deployment as `examples/kubernetes/`, with values (seven claims with `existingClaim`, optional Ingress, `extraModelPaths`), an opt-in models init container (`models.enabled`, off by default because every start re-hashes the lock: a catalog profile, or a `models.lock` you supply, from a ConfigMap). `version` and `appVersion` are `VERSION`, and the images default to `appVersion`'s tags. A release pushes it to `oci://ghcr.io/pixeloven/charts/comfyui`; `ci/` holds the values files `make validate` renders it with |
| `skills/`, `.claude-plugin/`, `package.json` | The **published** consumer skills plugin. See `skills/README.md`. |
| `.agents/skills/` (and `.claude/skills/` symlinks) | Local skills for agents working on this repo. Not published. |
| `VERSION`, `VERSIONING.md`, `CHANGELOG.md` | The single release line |
| `.github/workflows/ci.yml`, `nightly.yml` | The only publishers |

## Images and profiles

Images are `ghcr.io/pixeloven/comfyui/<name>`. The bake targets:

| Group | Targets | Notes |
|---|---|---|
| `runtime` | `runtime-{cuda,cpu,rocm,xpu}` | The base layers |
| `core` | `core-{cuda,cpu,rocm,xpu}` | ComfyUI plus torch from `TORCH_INDEX` = `cu130` / `cpu` / `rocm7.2` / `xpu` |
| `cuda` | `runtime-cuda`, `core-cuda`, `complete-cuda` | `complete` = core + `extra-requirements.txt`, portable across CUDA GPUs |
| `cuda-arch` | `complete-cuda-sm{80,86,89,90,120}` | Complete + one SageAttention 2.2.0 wheel per compute capability. Built separately so an ABI break cannot block the generic CUDA images. |
| `mcp`, `comfyctl` | `mcp`, `comfyctl` | Independent of the runtime images |
| (none) | `mcp-convert` | `mcp` plus Playwright and Chromium's headless shell, for UI-to-API conversion (#167): the same Dockerfile with `RELAY_CONVERT=1`, conversion on (`COMFYUI_MCP_CONVERT=1`). In `all`; CI's `relay-convert` job probes it and `build-mcp-convert` publishes it, apart from `relay` and `build-mcp`, so it never holds back `mcp`; the release needs all four |
| `all` | all of the above | |

The five Compose examples map to `core:cuda`, `complete:cuda`, `core:cpu`, `core:rocm`
and `core:xpu`. `README.md` documents them, and `docs/user-guides/performance.md`
has the SageAttention architecture table. `examples/kubernetes/` runs `core:cpu`, with
the `mcp` image as an opt-in sidecar; its own `README.md` documents it.

**Version coupling.** The SageAttention wheels come from
`pixeloven/SageAttention-Wheels` and are built for **cu130, torch 2.13.0 and
cp312**, each pinned by URL *and* sha256. That release can be re-uploaded in
place, which is why the sha256 pin matters. Core installs torch **unpinned** from the
`TORCH_INDEX` wheel index, and Python comes from Ubuntu 24.04 (3.12). If the
index moves torch, or the CUDA base or Python changes, the `cuda-arch` build
fails its import check. The generic CUDA images still publish, so the `cuda-sm*`
tags quietly stop moving until the wheels are rebuilt.

## Tag model

These come from `VERSIONING.md` and the `context` job in `ci.yml`. A tag answers exactly one question:

| Tag | Means | Written by |
|---|---|---|
| `<runtime>-<sha8>` + `<runtime>-latest` | a build of our `main` | push to `main` (`PUBLISH_LATEST=true` only there) |
| `<runtime>-X.Y.Z` | our packaging, released | a `vX.Y.Z` tag |
| `<runtime>-nightly` | upstream ComfyUI **master**, resolved to a commit | `nightly.yml`, 02:00 UTC; Sundays bypass cache |

`mcp` and `comfyctl` use the same scheme without the runtime prefix, and `comfyctl`
also gets `X.Y`. A PR build never pushes. **What ComfyUI is inside** is stated
only by the `org.opencontainers.image.version` label, which is set from
`COMFYUI_VERSION` (tag, branch or commit SHA; a release requires `vX.Y.Z`).
There is no date tag. Which build of *this repo* an image is, is stated on every
image by `io.github.pixeloven.comfyui-docker.version` (`X.Y.Z`, `<sha8>`,
`nightly`, or `dev` locally) and `org.opencontainers.image.revision` (the
commit), from bake's `_labels` target, which every target inherits (#89).
The nightly sets `PUBLISH_CACHE=false`, so only CI on `main` and tags writes the
`*-cache` tags (#176).

## Data contract

- Volumes, with their example env override: `/app/models` (`COMFY_MODEL_PATH`), `/app/custom_nodes`
  (`COMFY_CUSTOM_NODE_PATH`), `/app/datasets` (`COMFY_DATASET_PATH`), `/app/input` (`COMFY_INPUT_PATH`),
  `/app/output` (`COMFY_OUTPUT_PATH`), `/app/temp` (`COMFY_TEMP_PATH`), `/app/user` (`COMFY_USER_PATH`).
  Config is `extra_model_paths.yaml`, mounted read-only at `/app/extra_model_paths.yaml`.
  The ComfyUI database is `/app/user/comfyui.db`.
- The node venv (#115): `startup.sh` makes `/app/user/__node_venv` as the runtime user
  (`--without-pip`, plus a `.pth` naming the image venv's `site-packages`) and runs ComfyUI
  from it, so custom-node dependencies land on the `user` volume and `/app/.venv` is never
  changed. Its `bin/` (with `pip`, `pip3` and `cm-cli` wrappers, and a `uv` that refuses
  any `install`, `sync` or `uninstall` after a `pip` argument (fail closed), but must let `uv pip freeze` through, since Manager
  runs it at start and `python -m uv` finds the wrapper) is first on the image's `PATH`. Every
  start repairs it idempotently, warns about image packages it shadows, and falls back to
  `/app/.venv` with a WARNING if it is unusable, if `/app/user/__manager` is neither writable nor
  holds Manager's subdirectories, or if `use_uv` and `use_unified_resolver` in its `config.ini`
  don't both read back as `False` (#223, #226): nothing about it, or about `config.ini`, may stop a start. With it on (`COMFY_ENABLE_NODE_VENV`, default `true`), startup forces
  `use_uv = False` and `use_unified_resolver = False` in `/app/user/__manager/config.ini`,
  because uv ignores the `.pth` and would reinstall the image's packages into it.
  `COMFY_MANAGER_SECURITY_LEVEL` (#125) writes Manager's `security_level` when set.
- `startup.sh` flags: `--base-directory /app`, `COMFY_PORT` (8188),
  `COMFY_ENABLE_MANAGER` (true), `COMFY_ENABLE_ASSETS` (true), `--cpu` when
  `COMFY_RUNTIME=cpu`, and `CLI_ARGS` as the whitespace-split escape hatch.
- Credentials: never in an image or a lock. `comfy.yaml`'s `auth:` maps a host to a
  `${ENV_VAR}` reference, and the schema rejects a literal. The examples pass
  `HF_TOKEN` and `CIVITAI_TOKEN` to the opt-in `fetch` service
  (`docker compose --profile models up`).

## Entrypoint contract (`services/comfy/core/entrypoint.sh`)

- **Installed** root-owned 0755 at `/usr/local/bin/entrypoint.sh`; must not live under
  `/app`. Its first line sets a fixed system `PATH`.
- **Started as root** (the Compose default): `PUID`/`PGID` default to 1000:1000.
  Anything non-numeric or above 65534 exits 1 immediately, and `PUID=0` prints a warning.
  The group and user are created only if missing: an existing entry with that ID is
  reused, and a new one is named `comfy-<PGID>` / `comfy-<PUID>`, because the image's
  own `comfy` (1000:1000) already holds the plain name. Nothing downstream uses the
  names: gosu and `chown` take the numeric IDs, and a created user's home is `/app`,
  which gosu exports as `HOME` (a reused user keeps its own home, e.g. 33 → `/var/www`).
  Creating an entry needs writable `/etc/passwd` and `/etc/group`. It then tightens
  their permissions (non-fatal) and warns if it cannot. `chown -h` is **non-recursive** and
  covers only `/app`, plus `/app/ComfyUI` and each volume root that exists and is not
  a symlink, because model stores run to terabytes. It runs only when the owner differs (#114),
  and a failed `chown` (`:ro`, root-squashed NFS) warns instead of exiting (#113). The
  supplementary groups root started with (`group_add`) are kept (#122): the user joins each
  (a nameless GID gets `comfy-<GID>`) and gosu gets `"$PUID"` alone, since gosu applies
  `/etc/group` membership only without a group in its spec; with a reused user whose passwd
  group isn't PGID it warns and uses `"$PUID:$PGID"` (never `usermod -g`, which regroups
  `/app` recursively). It logs `Starting with UID:GID = x:y`, then `exec gosu`.
- **Started non-root** (Kubernetes `runAsUser`): no gosu. It appends `/etc/passwd` and
  `/etc/group` entries when the UID or GID has none, logs `Starting as non-root
  UID:GID = x:y`, and execs directly.
- `dockerfile.comfy.core` makes that work: venv `site-packages` dirs and `bin`,
  `.cache`, the volume roots, `/app`, `/app/ComfyUI`, `/etc/passwd` and `/etc/group`
  are world-writable, and `PYTHONDONTWRITEBYTECODE=1`. `complete` re-applies the
  venv permissions after its own installs, and any new install layer must do the same.
  `/app/ComfyUI/custom_nodes` is a symlink to `/app/custom_nodes`, so comfy-cli, which
  installs into `<workspace>/custom_nodes`, lands on the volume (#126). Run comfy-cli
  as the runtime user (`docker exec -u <PUID>`): under root its installs are root-owned
  and ComfyUI fails on them with `PermissionError`. Never bind-mount the symlink path
  (it silently hides the volume) or list it in `extra_model_paths.yaml` (`folder_paths`
  de-duplicates by string, not realpath, so every pack loads twice).
- `dockerfile.comfy.core` also drops setuid/setgid bits from every file in its final
  stage, since nothing in the image needs them. The last two `RUN`s of `core` and of
  `complete` assert that no setuid/setgid file and no file with capabilities remain,
  so a later apt layer fails the build rather than silently undoing the strip; a new
  stage needs the same assertions. The examples
  run every service with `no-new-privileges:true`.

## Container standards

- **Base images:** official `nvidia/cuda` for CUDA. `ubuntu:24.04` for cpu, rocm and xpu,
  with the accelerator coming from PyTorch's official wheel index (not an official
  Python image). `python:3.13-slim` for `mcp` (comfyrelay), and `python:*-alpine` for `comfyctl`.
  Only the `mcp` image pins its bases by digest (the `comfyctl` image's build-only uv stage
  is the same digest-pinned uv); `nvidia/cuda:13.0.2-base-ubuntu24.04`,
  `ubuntu:24.04` and `python:3.13-alpine` are pinned by tag alone.
- **Docker Hub images come through `mirror.gcr.io`**, never `docker.io`: Docker Hub's
  anonymous pull limit failed every CI run. Official images are
  `mirror.gcr.io/library/<name>`, others `mirror.gcr.io/<owner>/<name>`, at the same tag
  and digest. That covers the `FROM`s, CI's actionlint, and the BuildKit image every
  `setup-buildx-action` names in `driver-opts`. The mirror holds only images Docker Hub
  serves often and can lag a moved tag, so check a new or bumped ref with
  `docker buildx imagetools inspect` on both. Dependabot has no `docker` ecosystem here.
- **Stop signal: the ComfyUI images keep the default (`SIGTERM`) on purpose** and set no
  `STOPSIGNAL` (#120). ComfyUI as PID 1 has no `SIGTERM` handler, so a stop waits out the
  grace period and a running prompt can finish (the drain). `STOPSIGNAL SIGINT` was tried
  and rejected: it kills the prompt worker (a daemon thread) at once, which can segfault
  torch mid-compute (exit 139) or truncate an output being saved. `SIGINT` stays a
  documented opt-in (`runtime-contract.md` → *Stopping*).
- **Multi-stage:** the venv, ComfyUI and torch are built in `builder` and copied into
  `core`. The runtime base keeps `build-essential` and `python3-dev`.
- **Layer order:** base, then apt, then torch, then the ComfyUI clone. Nightly busts only the
  clone layer, which is why a weekly cache-free rebuild exists.
- **Arbitrary UID:** see *Entrypoint contract*. No image defines a `HEALTHCHECK`.

## Dependency rules

- Extra Python packages go in a requirements file (`extra-requirements.txt` for
  complete), never inline `pip install` in a Dockerfile. There are two exceptions,
  and both are deliberate: the torch family is installed with `--index-url` (never
  `--extra-index-url`, which lets PyPI's torch win and splits the CUDA ABI), and
  SageAttention is installed from a sha256-checked wheel.
- **Custom nodes are not baked into images.** They are installed at runtime onto the
  `/app/custom_nodes` volume (through Manager or a mount). `complete` pre-installs the
  Python *dependencies* common nodes need, because a missing import crash-loops ComfyUI.
  `comfy.yaml` covers **models only** today. `comfy-lock.yaml` has a hand-written
  `custom_nodes` section in ComfyUI-Manager's snapshot shape, and nothing here applies it.
  Manager's `cm-cli restore-snapshot` 4.2.2 can't apply it unattended: it skips registry
  packs' dependencies, clones git packs at HEAD rather than `hash`, and exits 0 on failure.
- Pins that move only on purpose: `COMFYUI_VERSION`, the SageAttention URL and sha256 values,
  `COMFY_DOCS_SHA` (CI's `docs-pin` job fails a PR whose pin isn't on Comfy-Org/docs `main`),
  comfyrelay's exact `mcp==` pin and `services/uv.lock`, `tini`'s apt version in
  `dockerfile.comfy.relay`, and for `mcp-convert` its exact `playwright==` pin, the Chromium
  revision and tree hash (its apt packages are named but unpinned, from the digest-pinned base's sources; Playwright moves about monthly for Chromium's fixes), the `sam2` commit in `extra-requirements.txt`, and GitHub Action versions
  (exact semver tags, bumped by Dependabot).

## Project invariants

These carry forward what was still true of the retired spec-kit constitution (v1.0.0), updated to the current repo:

1. **Containers first, one per profile.** Multi-stage builds, and every published
   image runs on its own.
2. **Profile isolation.** Each example is its own Compose project, with its own
   container name and `./data`. A profile difference is a bake `arg` or a
   documented env var, never shared runtime state.
3. **GPU and performance transparency.** Accelerator-specific work stays in its own
   target. SageAttention takes effect only in `cuda-sm*` with `--use-sage-attention`,
   and never enters the generic, CPU, ROCm or XPU images. Resource needs are
   documented in `README.md` and `docs/user-guides/performance.md`, but not yet
   per profile.
4. **Data boundaries.** User data lives on volumes and survives a rebuild. Every
   path can be overridden, and no user data or credentials go into an image.
5. **Provenance.** Only CI publishes. Each tag answers one question (see *Tag model*),
   and `VERSIONING.md` is authoritative for semver. Treat any other breaking change
   to deployment (an env var, a volume path, a tag, a removed profile or example)
   as a protected seam for the owner to classify.
6. **Workflow.** A change to shared layers (`runtime`, `core`, `entrypoint.sh`,
   `startup.sh`) affects every profile, so verify every example it can reach.
   Compose changes stay backward compatible with existing volume mounts. A new env
   var is documented in `README.md`, the relevant user guide, and every example's
   `.env.example`. Moving `COMFYUI_VERSION` is a deliberate, reviewed commit, and the
   nightly is what follows upstream. No automation bounds how far the stable pin
   lags: it sat five weeks behind before 2.3.0.

## comfyrelay tool rules

Each rule below was a review finding at least once:

- **Delegate to ComfyUI; don't copy it.** Read the live API (`/object_info`, `/prompt`, `/docs`, `/templates`) instead of re-implementing its checks or bundling what it already serves. The local validator that wrongly refused a valid graph (#145) is why. Tests cover our behaviour, not ComfyUI's.
- **Optional enrichment never fails the main call.** A fetch that only adds detail to a tool's answer, such as node help (#163) or the agent template index (#164), has a short total time bound. Any failure or timeout drops the detail and leaves the answer as it would have been without it.
- **Cap everything that comes from ComfyUI's data** before it reaches an agent: strings, lists and bodies (help is 64 KB at most, and search fields have fixed widths). Treat ComfyUI's data as untrusted input.

## Verification commands

These match what CI runs:

```sh
cd services && uv run --locked pytest -q         # every member; add -m "not network" offline; gated cases skip without HF_TOKEN
cd services && uv run --locked comfyctl fetch check ../comfy.yaml ../comfy-lock.yaml
uvx --from ./services/comfyctl comfyctl fetch check comfy.yaml locks/preview.yaml --profile preview --parent comfy-lock.yaml
make validate                                    # bake --print all, every example's compose config,
                                                 # kubeconform over examples/kubernetes, and the Deployments the with-mcp and with-models patches make (needs kubectl),
                                                 # and helm lint plus kubeconform over charts/comfyui rendered with each values file
docker buildx bake <target|group> --load         # or make cuda / cpu / rocm / xpu
make smoke                                       # builds core-cpu, boots it; SMOKE_NETWORK=host without a docker0 bridge
IMAGE_LABEL=local docker buildx bake mcp --load  # the mcp image; its build probes the server. Without a docker0 bridge, bake's
                                                 # network=host isn't honoured: docker buildx build --network host with the args from bake --print mcp
tests/relay/run.sh [--network host] --comfyui <core-cpu image> ghcr.io/pixeloven/comfyui/mcp:local
                                                 # mcp-convert too: run.sh gives it /tmp and converts a template through it
tests/relay/corpus.sh --comfyui <core-cpu image> <mcp-convert image>
                                                 # D8's corpus (#167): every open template through the relay, against the frontend's
                                                 # own export and ComfyUI's /prompt validation, never queued. Needs the convert
                                                 # extra's Chromium on the host; CI's `mcp-convert template corpus` workflow runs it when
                                                 # the relay, its lock, its Dockerfile, the mcp-convert target or COMFYUI_VERSION changes
docker run --rm -v "$PWD":/repo:ro -w /repo mirror.gcr.io/rhysd/actionlint:1.7.7@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9 -color
                                                 # by digest (#121); bump tag and digest together, by hand
                                                 # CI's lint-workflows also shellchecks each .github/actions/*/action.yml
                                                 # run: block, as bash, with the same image's shellcheck
```

`make smoke` builds `core:cpu-smoke` from the tree and runs `tests/smoke/run.sh`,
which is also what CI runs through the `.github/actions/smoke-cpu` composite action:
the `smoke-cpu` job on image-touching PRs and `main`, and `smoke-gate` on a `v*` tag.
The script starts the image as root with `PUID`/`PGID` 1001, Manager off, and all
seven volume roots bind-mounted from `root:root 0755` sources. It fails unless:

- `/system_stats` answers within `SMOKE_TIMEOUT` (300 s);
- ComfyUI runs as 1001:1001;
- each root ends up owned by 1001:1001 and writable;
- `comfyui.db` is 1001:1001;
- a fixture pack (`tests/smoke/fixtures/smoke_dev_pack`) bind-mounted at
  `/app/custom_nodes/smoke_dev_pack` from a 4321:4321 source loads (its class is
  in `/object_info`, then left out of the node comparison), and its source is
  still 4321:4321 (#180);
- no `comfy_extras` module fails to import;
- with the opt-in `--stop-signal SIGINT` and Manager off, `docker stop` makes an idle
  ComfyUI exit 0 within 5 s, started as root and, in a second volume-less container, as
  non-root 1001:1001 (#120). Only the idle opt-in path is checked, not the default `SIGTERM`;
- on the same ComfyUI version as the baseline, no node class is missing.

It also boots once more as root with `/app/models` mounted `:ro` from a 4321-owned source,
`--group-add 44 --group-add 12345` and `COMFY_ENABLE_MANAGER=Yes`, and fails unless it answers,
the source keeps its owner, PID 1's `Groups` include both GIDs, and `/v2/manager/version` answers.

The baseline is an image main already published, pulled from GHCR, never a repo
file. `make smoke` uses `core:cpu-latest` (`SMOKE_BASELINE` overrides it). CI uses
`core:cpu-<sha8>` of the PR's merge-base with main, the previous main tip, or the
tag's own commit, and falls back to `cpu-latest`. After a pin bump, the added,
removed and changed classes go to `node-diff.md` and the job summary as a report.
A baseline that can't be pulled fails the run.

`make smoke` and the `smoke-cpu` job then run `tests/smoke/node-deps.sh` on the same
image: it `cm-cli install`s `comfyui-image-saver@1.26.1` (dependency `piexif`, three tries)
under PUID/PGID 1001, restarts, recreates the container as non-root 1001:1001 with
`COMFY_MANAGER_SECURITY_LEVEL=strong`, and checks the pack still loads (the #115 check,
first), then that `piexif` imports from the node venv, `use_uv` was forced off, the reboot
route answers 403, and `docker diff` shows nothing under `/app/.venv`. Then two starts
with a root-owned `__manager` (one holding `use_uv = True`, the #223 crash; one with no Manager
subdirectories) must boot from `/app/.venv`. A last start, as non-root on a fresh user volume
with a malformed `config.ini`, must make the venv, only warn and fall back; after a restart
with a valid file it must repair a half-made venv, and its `uv` wrapper must refuse
`uv -q pip install`, `uv --preview-features X pip install` and
`uv --python-fetch automatic pip install` but allow `python -m uv pip freeze`. It needs the Comfy Registry and PyPI.

On a tag, `smoke-gate` runs before anything pushes, and every pushing job needs it,
so a failed smoke test holds back the image pushes and the GitHub Release (#138).
Nothing else boots the non-root start, and nothing boots the other profiles or any GPU image.

`uv run` creates `services/.venv`, which `.gitignore` covers (`.venv/`), but
stage files by name anyway. No Python or shell linter or formatter is configured. The one
exception is actionlint, which runs shellcheck over the workflow `run:` blocks, and
the `lint-workflows` step that runs the same shellcheck over the composite actions'
`run:` blocks, which actionlint skips; `entrypoint.sh` and `startup.sh` are not linted.
