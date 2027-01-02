# ComfyUI Core - GPU

## Overview
This example starts the **Core** ComfyUI image in **GPU (CUDA)** mode.

**Use Case:**
- Standard minimal installation.
- Base for building custom environments.

## Prerequisite
- NVIDIA GPU with drivers installed.
- NVIDIA Container Toolkit installed.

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
