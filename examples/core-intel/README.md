# Core Intel (XPU)

Linux deployment for Intel Arc GPUs using the upstream PyTorch XPU wheels. The
host must expose `/dev/dri` and have a current Intel compute runtime and driver.

```bash
cp .env.example .env
# Adjust VIDEO_GID and RENDER_GID to match the host, then:
docker compose up -d
```

Use `CLI_ARGS=--oneapi-device-selector=...` when a host has multiple Intel
devices and a specific selector is required.

## Access From Other Devices
The port is published on `127.0.0.1`, so only this computer can reach ComfyUI.
To open it to other devices, set `COMFY_BIND_ADDRESS=0.0.0.0` in `.env` and run
`docker compose up -d` again. ComfyUI has no sign-in: anyone who can reach the
port can use it, so open it only on a network you trust. See
[Port](../../docs/user-guides/runtime-contract.md#port).
