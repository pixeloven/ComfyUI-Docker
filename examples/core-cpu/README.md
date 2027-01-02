# ComfyUI Core - CPU

## Overview
This example starts the **Core** ComfyUI image in **CPU-only** mode.

**Use Case:**
- Minimal installation.
- Testing on non-GPU hardware.
- CI/CD pipelines.

## Usage
```bash
cp .env.example .env
docker compose up -d
```
Access ComfyUI at `http://localhost:8188`.

## Access From Other Devices
The port is published on `127.0.0.1`, so only this computer can reach ComfyUI.
To open it to other devices, set `COMFY_BIND_ADDRESS=0.0.0.0` in `.env` and run
`docker compose up -d` again. ComfyUI has no sign-in: anyone who can reach the
port can use it, so open it only on a network you trust. See
[Port](../../docs/user-guides/runtime-contract.md#port).

## Developing a Node Pack
`docker-compose.dev-pack.yml` mounts a custom node pack's source into the
container. Set its `source` and `target`, then:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev-pack.yml up -d
```
See [Developing a Node Pack](../../docs/user-guides/runtime-contract.md#developing-a-node-pack)
in the runtime contract.
