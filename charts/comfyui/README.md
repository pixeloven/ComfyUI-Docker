# ComfyUI Helm Chart

ComfyUI on Kubernetes or k3s, from this repository's images: a Deployment, one
PersistentVolumeClaim per data volume, and a Service, plus an optional Ingress,
an optional model fetch before ComfyUI starts, and an optional
[MCP sidecar](../../services/comfyrelay/README.md) for agents.

The defaults run the `core` CPU image, so `helm install` works on any cluster with a
default StorageClass and no GPU. It is the same deployment as
[`examples/kubernetes/`](../../examples/kubernetes/README.md), with values in
place of hand edits.

## Install

The chart is published to GHCR with every release, as an OCI artifact:

```bash
helm install comfyui oci://ghcr.io/pixeloven/charts/comfyui --version X.Y.Z
kubectl rollout status deployment/comfyui
kubectl port-forward service/comfyui 8188:8188
```

Then open **http://localhost:8188**. From a clone, install `charts/comfyui`
instead of the OCI reference.

**The chart version is the repository's version.** Chart `X.Y.Z` defaults to the
`X.Y.Z` images, `core:cpu-X.Y.Z`, `comfyctl:X.Y.Z` and `mcp:X.Y.Z`, and
`VERSIONING.md` says what changes between versions. Pin the images by digest as
well: each release lists them in `IMAGE-DIGESTS.txt`.

```yaml
image:
  tag: cpu-X.Y.Z
  digest: sha256:<digest>
```

## What It Deploys

| Resource | What it is |
|----------|------------|
| Deployment | One ComfyUI pod with the `Recreate` strategy, since the `ReadWriteOnce` claims and the SQLite database can't be shared by two pods. It runs as UID/GID `1000`, with a readiness probe on `/system_stats` |
| PersistentVolumeClaims | Seven, one per volume root under `/app`: `models`, `custom-nodes`, `datasets`, `input`, `output`, `temp` and `user` |
| Service | ClusterIP on port 8188, plus 9000 when the MCP sidecar is on |
| Ingress | Off by default |
| ConfigMaps | Only for `extraModelPaths` and a `models.lock` you supply |

The [runtime contract](../../docs/user-guides/runtime-contract.md) describes what
the images promise: the environment variables, the volume paths and how the
container starts under a UID.

## Values

`values.yaml` documents every value. The ones you'll most likely set:

| Value | Default | What it does |
|-------|---------|--------------|
| `image.repository`, `image.tag`, `image.digest` | `ghcr.io/pixeloven/comfyui/core`, `cpu-<appVersion>`, empty | The ComfyUI image |
| `env` | Manager and assets on, `CLI_ARGS` empty | The runtime contract's settings |
| `extraEnv` | `[]` | More container env entries |
| `resources` | 1–4 CPU, 4–16 GiB, 5–20 GiB ephemeral storage | ComfyUI's requests and limits |
| `persistence.<root>.existingClaim` | empty | Use a claim you made, rather than one the chart creates |
| `persistence.<root>.storageClass`, `.size`, `.accessModes` | the cluster default, sizes from 5 Gi to 100 Gi, `ReadWriteOnce` | The claims the chart creates |
| `persistence.<root>.enabled` | `true` | `false` gives that root an `emptyDir`, which is lost with the pod |
| `ingress.enabled`, `.className`, `.hosts`, `.tls` | off | An Ingress to the ComfyUI port |
| `nodeSelector`, `tolerations`, `affinity`, `runtimeClassName`, `priorityClassName` | unset | Placement, for a GPU node for example |
| `terminationGracePeriodSeconds` | `30` | How long a running prompt gets when the pod stops |
| `extraModelPaths` | `{}` | The contents of `/app/extra_model_paths.yaml` |
| `extraVolumes`, `extraVolumeMounts` | `[]` | More volumes, such as a model share |
| `models.*` | off | The model fetch (below) |
| `mcp.*` | off | The MCP sidecar (below) |

`<root>` is `models`, `customNodes`, `datasets`, `input`, `output`, `temp` or
`user`.

**Uninstalling deletes the claims the chart created**, and the data on them. To
keep one, give it the `helm.sh/resource-policy: keep` annotation
(`persistence.models.annotations`), or create the claim yourself and pass it as
`existingClaim`.

### NVIDIA GPU

Use a `cuda` image, and request a GPU:

```yaml
image:
  tag: cuda-X.Y.Z        # or the complete image: repository ghcr.io/pixeloven/comfyui/complete
resources:
  limits:
    nvidia.com/gpu: 1
    memory: 32Gi
```

Add the `runtimeClassName`, `nodeSelector` and `tolerations` your cluster's GPU
nodes need. The CUDA images set `NVIDIA_VISIBLE_DEVICES=all`: on a node where the
NVIDIA runtime is the default, a pod that requests no GPU can still see every GPU.

### Extra Model Paths

`extraModelPaths` is written to `/app/extra_model_paths.yaml`, which ComfyUI
loads when it exists. Each key is a section, and ComfyUI searches the sections in
the order [Model Search Order](../../docs/user-guides/data.md#model-search-order)
describes. Mount what the sections point at with `extraVolumes` and
`extraVolumeMounts`. A read-only model share searched after the local models:

```yaml
extraModelPaths:
  local:
    is_default: true
    base_path: /app
    checkpoints: models/checkpoints/
    loras: models/loras/
  shared:
    base_path: /mnt/shared-models/
    checkpoints: checkpoints/
    loras: loras/
extraVolumes:
  - name: shared-models
    persistentVolumeClaim:
      claimName: shared-models
      readOnly: true
extraVolumeMounts:
  - name: shared-models
    mountPath: /mnt/shared-models
    readOnly: true
```

A changed `extraModelPaths` restarts the pod.

## Fetching Models (Opt-In)

With `models.enabled`, an init container runs the
[`comfyctl` image](../../docs/user-guides/runtime-contract.md#the-comfyctl-image)
before ComfyUI starts, and fetches a lock into the models volume:

```bash
helm upgrade --install comfyui oci://ghcr.io/pixeloven/charts/comfyui --version X.Y.Z \
  --set models.enabled=true --set models.profile=preview
kubectl logs deployment/comfyui -c models
```

`models.profile` picks a lock from the catalog the image carries at
`/catalog/locks/<profile>.yaml`:

| Profile | What it fetches | Download |
|---------|-----------------|----------|
| `preview` | The TAESD preview decoders | 9.5 MB |
| `image` | Qwen-Image (fp8) with its text encoder and VAE, and an upscaler | about 30 GB |
| `image-fast` | `image`, plus a 4-step Lightning LoRA | about 32 GB |
| `everything` | Every model in the catalog: today the same as `image-fast` | about 32 GB |

The catalog is the one in the `comfyctl` image you pin, so pin it by digest
(`models.image.digest`). A new version can change a profile; `VERSIONING.md` →
*The model catalog* says when that is a major change.

**Your own lock.** Set `models.lock` to a lock's YAML, and it is fetched instead of
the profile, from a ConfigMap:

```bash
helm upgrade --install comfyui oci://ghcr.io/pixeloven/charts/comfyui --version X.Y.Z \
  --set models.enabled=true --set-file models.lock=comfy-lock.yaml
```

Only the models volume is mounted, so the lock may install only under `models/`.
Write it with `comfyctl fetch resolve`, as
[the `comfy-manifest` skill](../../skills/comfy-manifest/SKILL.md) describes. A
ConfigMap holds at most 1 MiB. A changed lock restarts the pod.

**Tokens.** Gated or private sources need `HF_TOKEN` or `CIVITAI_TOKEN`. Put them
in a Secret and name it in `models.tokensSecret`. Both keys are optional, and public
files fetch without the Secret:

```bash
kubectl create secret generic comfyui-model-tokens --from-literal=HF_TOKEN="<your token>"
```

**Every pod start re-hashes the whole lock**, which is why the fetch is off by
default. The fetch reads each file that is already present in full and checks its
sha256, and downloads only what is missing or wrong. For `preview` that is
nothing, but the `image` profiles are about 30 GB, read back from the volume on
every start before ComfyUI can begin. If that matters, fill the volume once and
turn the fetch off again, or run the fetch as a Job when the catalog changes.

The init container runs under the pod's UID with a read-only root filesystem, and
`fsGroup` is what lets it write the models volume.

## The MCP Sidecar (Opt-In)

With `mcp.enabled`, the [`mcp` image](../../services/comfyrelay/README.md) runs
beside ComfyUI in the same pod. It reaches ComfyUI over the pod's loopback, and
serves agents on port 9000 at `/mcp`, behind a token of at least 32 characters. It
installs and restarts nothing. Create the token's Secret first, since the chart
won't render without it:

```bash
kubectl create secret generic comfyui-mcp \
  --from-literal=COMFYUI_MCP_HTTP_TOKEN="$(openssl rand -hex 32)"
helm upgrade --install comfyui oci://ghcr.io/pixeloven/charts/comfyui --version X.Y.Z \
  --set mcp.enabled=true --set mcp.existingSecret=comfyui-mcp
```

The Service then also exposes port 9000, so agents inside the cluster reach it at
`http://comfyui:9000/mcp`. From your machine, port-forward it as
[`examples/kubernetes/`](../../examples/kubernetes/README.md#adding-the-mcp-sidecar-opt-in)
describes. Set its other options, such as `COMFYUI_MCP_PROFILES` or
`COMFYUI_PUBLIC_URL`, in `mcp.extraEnv`. The
[runtime contract](../../docs/user-guides/runtime-contract.md#the-mcp-image) lists them.

## How the Container Starts

The pod sets `runAsUser`, so the entrypoint takes its non-root path: no
`PUID`/`PGID`, no `chown`, no `gosu`. `fsGroup` is what makes the claims writable.
`fsGroupChangePolicy: OnRootMismatch` skips the kubelet's ownership walk once a
volume's root is right, but the first mount of a large model store still walks
every file. To run as another UID, change `podSecurityContext.runAsUser`,
`runAsGroup` and `fsGroup` together. `examples/kubernetes/README.md` explains
both, and what is lost on restart.

## Validation

`make validate` lints the chart and checks what it renders, with its defaults and
with each values file under `ci/`, against the Kubernetes 1.36.4 schemas with
kubeconform. Both tools run through Docker, pinned by digest. CI runs the same
checks.
