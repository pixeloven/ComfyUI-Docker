# Data Management

Understanding the data directory structure and how to organize models, workflows, and custom nodes.

## Directory Structure

All persistent data is stored in `./data/` with subdirectories that map to ComfyUI's structure at `/app/`:

```
data/
├── models/              → /app/models (AI models, checkpoints, LoRAs)
├── custom_nodes/        → /app/custom_nodes (Extensions and plugins)
├── datasets/            → /app/datasets (Native LoRA trainer datasets)
├── input/               → /app/input (Input images and workflows)
├── output/              → /app/output (Generated images)
├── temp/                → /app/temp (Temporary files)
└── user/                → /app/user (User configs and saved workflows)
```

### Mount Modes

| Directory | Purpose | Mount Mode |
|-----------|---------|------------|
| `models/` | AI models, checkpoints, LoRAs, VAEs | Read-write (`:rw`) |
| `custom_nodes/` | Custom node extensions | Read-write (`:rw`) |
| `datasets/` | Training datasets | Read-write (`:rw`) |
| `input/` | Input images and workflow files | Read-write (`:rw`) |
| `output/` | Generated images and results | Read-write (`:rw`) |
| `temp/` | Temporary processing files | Read-write (`:rw`) |
| `user/` | Saved workflows and settings | Read-write (`:rw`) |

## Model Organization

### Model Directory Structure

ComfyUI expects models in specific subdirectories under `data/models/`:

```
data/models/
├── checkpoints/         # Stable Diffusion checkpoints (.safetensors, .ckpt)
├── loras/              # LoRA files
├── vae/                # VAE models
├── embeddings/         # Text embeddings (Textual Inversion)
├── controlnet/         # ControlNet models
├── clip/               # CLIP models
├── clip_vision/        # CLIP vision models
├── upscale_models/     # Upscaling models (ESRGAN, etc.)
├── style_models/       # Style transfer models
├── diffusion_models/   # Diffusion/UNet model components
├── text_encoders/      # T5, CLIP, and language encoders
├── audio_encoders/     # Native audio workflow encoders
├── latent_upscale_models/
├── model_patches/
├── background_removal/
├── frame_interpolation/
├── geometry_estimation/
├── optical_flow/
└── detection/
```

### Adding Models

**Download from:**
- [Civitai](https://civitai.com/) - Community models
- [Hugging Face](https://huggingface.co/models?pipeline_tag=text-to-image) - Official models
- [ComfyUI Model Database](https://registry.comfy.org/) - Curated models

**Place in appropriate directory:**
```bash
# Example: Add a checkpoint
data/models/checkpoints/my-model.safetensors

# Example: Add a LoRA
data/models/loras/my-lora.safetensors

# ComfyUI auto-detects new models (no restart needed)
```

## Workflows

### Location

Workflows are saved as JSON files in:
```
data/user/default/workflows/
```

### Save & Load

- **Save**: Click "Save" in ComfyUI interface → enter name → stored as `.json`
- **Load**: Click "Load" button or drag-and-drop `.json` file into interface

### Backup & Share

```bash
# Backup workflows
cp -r data/user/default/workflows/ ~/backups/workflows-$(date +%Y%m%d)

# Share workflow
cp data/user/default/workflows/my-workflow.json ~/shared/
```

## Custom Nodes

### Location

Custom nodes are installed in:
```
data/custom_nodes/
```

### Core Mode

Install manually by cloning into the directory:
```bash
cd data/custom_nodes/
git clone https://github.com/author/ComfyUI-CustomNode.git
```

Then restart the container (see [Running Containers](running.md)).

### Complete Mode

Complete mode includes pre-installed Python dependencies for common custom node setups. Custom nodes can be added by cloning them into `data/custom_nodes/` or through the registry-backed Manager interface.

## Custom Paths

Override default paths using environment variables. See [Running Containers](running.md) for configuration details.

**Example environment variables:**
```bash
COMFY_MODEL_PATH=/mnt/shared/models
COMFY_OUTPUT_PATH=/mnt/fast-ssd/outputs
COMFY_CUSTOM_NODE_PATH=./my-nodes
```

### Advanced: Extra Model Paths

For additional model paths, edit the `extra_model_paths.yaml` next to your compose
file, which the examples mount at `/app/extra_model_paths.yaml`:

```yaml
my_models:
  base_path: /mnt/external/models/
  checkpoints: checkpoints/
  loras: loras/
```

Then mount the path in docker-compose.yml:
```yaml
volumes:
  - /mnt/external/models:/mnt/external/models:ro
```

## Sharing Storage Between Installs

Several ComfyUI installs, containers or desktop installs, can share one network
share (NFS or SMB). Share only the folders that tolerate concurrent use, and keep
the rest local to each install:

| Folder | Where it lives | Why |
|--------|----------------|-----|
| User directory (`comfyui.db`, settings, Manager state) | **Local**, one per install | SQLite's locking is unreliable over NFS, so the database must never sit on a network share |
| Custom nodes, temp | Local, one per install | Each install's nodes and their dependencies belong to that install |
| Input | Shared | Every install sees the same source images |
| Output | Shared, **one folder for all installs** | See [Output filename prefixes](#output-filename-prefixes) |
| Workflow library (`user/default/workflows`) | Shared | A shared subfolder of the local user directory |
| Models | Local primary, then shared folders (see [Model search order](#model-search-order)) | Downloads stay local; the catalog is read from the share |

### Mounting the Shared Folders

The image starts ComfyUI with `--base-directory /app`, so every folder is a fixed
path under `/app` (see [Volumes](runtime-contract.md#volumes)). Mount the share at
those paths, and nest the workflow library inside the local user volume:

```yaml
services:
  comfyui:
    volumes:
      - ./data/user:/app/user                                   # local
      - ./data/custom_nodes:/app/custom_nodes                   # local
      - ./data/temp:/app/temp                                   # local
      - ./data/models:/app/models                               # local primary
      - /mnt/share/comfyui/input:/app/input                     # shared
      - /mnt/share/comfyui/output:/app/output                   # shared
      - /mnt/share/comfyui/workflows:/app/user/default/workflows # shared
      - /mnt/share/models/catalog:/mnt/catalog:ro               # managed, read-only
      - /mnt/share/models/testing:/mnt/testing                  # shared, writable
      - ./extra_model_paths.yaml:/app/extra_model_paths.yaml:ro
```

With `COMFY_INPUT_PATH` and `COMFY_OUTPUT_PATH` in `.env`, the example Compose files
already mount the first two. The workflow, catalog and test-model mounts are lines
you add. How the entrypoint treats a read-only or root-squashed mount is in
[Started as Root](runtime-contract.md#started-as-root).

Run every install that shares these folders with the same `PUID:PGID`, and desktop
installs as the matching user. Startup chowns each mounted volume root to its own
`PUID:PGID` ([Started as Root](runtime-contract.md#started-as-root)), so installs
with different IDs take the shared input and output folders from each other, and
can't overwrite each other's files.

Before the first start, create the nested mountpoint as the host user that matches
`PUID:PGID` (`mkdir -p data/user/default/workflows`). Otherwise Docker creates
`data/user/default` as root to hold the workflow mount, startup's non-recursive
chown leaves it root-owned, and ComfyUI can't save its settings there.

A desktop install that isn't in a container sets the same split with ComfyUI's own
flags. Each one overrides `--base-directory` for its folder:

```bash
python main.py \
  --user-directory /home/me/comfyui/user \
  --input-directory /mnt/share/comfyui/input \
  --output-directory /mnt/share/comfyui/output \
  --extra-model-paths-config /home/me/comfyui/extra_model_paths.yaml
```

`--user-directory` must be an absolute path to a directory that already exists. No
flag moves only the workflow library, so link or mount the shared folder at
`<user directory>/default/workflows`. In the container, don't pass these flags
through `CLI_ARGS`: mount at the `/app` paths instead.

The `extra_model_paths.yaml` under [Model Search Order](#model-search-order) uses
container paths. On a desktop install, set `local.base_path` to the ComfyUI
directory that holds `models/`, and the `catalog` and `testing` `base_path` values
to where the share is mounted on that machine.

### Output Filename Prefixes

ComfyUI picks the next file number by listing the target folder and adding one to
the highest counter it finds for that prefix. Two installs that save the same
prefix to the same folder at the same moment can pick the same number, and one
overwrites the other. Give every install its own prefix, in the form
`<who>/<topic>/<name>`, in each save node's `filename_prefix`:

```text
alice/portraits/ComfyUI   → output/alice/portraits/ComfyUI_00001_.png
bob/portraits/ComfyUI     → output/bob/portraits/ComfyUI_00001_.png
```

The folders in the prefix are created under the output folder as needed, so all
installs share one output folder without sharing a counter.

### Model Search Order

ComfyUI searches each model type's paths in order and loads the first file with a
matching name. Use this order:

1. **Local primary**: the install's own `/app/models`, marked `is_default: true`.
   `is_default` moves a path to the front of the list, which also makes it where
   models are downloaded to.
2. **Managed catalog**: the curated models on the share, mounted read-only.
3. **Shared test models**: a writable folder for models under evaluation. It is
   never a download target. When a test model has the same name as a catalog
   model, the catalog copy wins, because it comes first.

Sections without `is_default` are appended in the order the file lists them:

```yaml
# extra_model_paths.yaml
local:
  is_default: true
  base_path: /app
  checkpoints: models/checkpoints/
  loras: models/loras/
  vae: models/vae/

catalog:
  base_path: /mnt/catalog/
  checkpoints: checkpoints/
  loras: loras/
  vae: vae/

testing:
  base_path: /mnt/testing/
  checkpoints: checkpoints/
  loras: loras/
```

Every key other than `base_path` and `is_default` is a model type (a folder name
from [Model Directory Structure](#model-directory-structure)) and a path relative
to `base_path`. List each type that each section provides.

### Custom Nodes and Read-Only Model Folders

Some custom nodes write sidecar files next to the models they read. Examples are
LoRA-Manager's `*.metadata.json` and rgthree's `*.rgthree-info.json`. On a read-only
catalog those writes fail, and the node may re-hash every model on each start.
Either configure the node to keep its cache somewhere writable and local, or check
how it behaves on each install before you rely on it.

## File Permissions

### Build-Time Ownership

All files under `/app` (including ComfyUI and the Python virtual environment) are owned by a `comfy` user (UID 1000, GID 1000) at build time. Package directories under venv `site-packages` and the venv entry-point directory are world-writable so ComfyUI Manager can add, replace, or remove custom-node dependencies regardless of the effective UID.

### Runtime Ownership

Files created in mounted volumes are owned by the runtime user:

- **Docker Compose**: Set `PUID` and `PGID` environment variables to match your host user (default: 1000:1000). The entrypoint uses `gosu` to run as that UID/GID.
- **Kubernetes**: Use `securityContext.runAsUser` and `fsGroup` to control file ownership. No PUID/PGID env vars needed.

**To set ownership (Docker Compose):**
```bash
# Use your user ID
id  # Shows your UID and GID

# Set in .env file
PUID=1000
PGID=1000
```

**Fix existing permissions:**
```bash
sudo chown -R $USER:$USER ./data
chmod -R 755 ./data
```

---

**See Also:**
- [Running Containers](running.md) - Configure paths via environment variables
- [Building Images](building.md) - Build with custom configurations
- [Performance Tuning](performance.md) - Optimize storage for performance
