# Core AMD (ROCm)

Linux deployment for supported AMD GPUs using the upstream PyTorch ROCm 7.2
wheels. The host must expose `/dev/kfd` and `/dev/dri`.

```bash
cp .env.example .env
# Adjust VIDEO_GID and RENDER_GID to match the host, then:
docker compose up -d
```

See the official [ComfyUI manual installation hardware notes](https://docs.comfy.org/installation/manual_install)
for the current supported GPU generations and optional compatibility settings.

## Access From Other Devices
The port is published on `127.0.0.1`, so only this computer can reach ComfyUI.
To open it to other devices, set `COMFY_BIND_ADDRESS=0.0.0.0` in `.env` and run
`docker compose up -d` again. ComfyUI has no sign-in: anyone who can reach the
port can use it, so open it only on a network you trust. See
[Port](../../docs/user-guides/runtime-contract.md#port).
