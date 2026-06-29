# MCP DevOps Server

> Give any AI agent safe, governed, read-only-by-default access to your Kubernetes clusters, Helm releases, and cloud ops — over the Model Context Protocol.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![Model Context Protocol](https://img.shields.io/badge/MCP-Model%20Context%20Protocol-6E56CF?style=flat-square&logo=anthropic&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-SDK-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?style=flat-square&logo=docker&logoColor=white)
![CI](https://img.shields.io/github/actions/workflow/status/suryaanandan1995-dotcom/mcp-devops-server/ci.yml?branch=main&label=CI&style=flat-square)
![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)

## Overview

**MCP DevOps Server** is a [Model Context Protocol](https://modelcontextprotocol.io) server that exposes a curated set of DevOps and Kubernetes tools to any MCP-capable AI agent — Claude Desktop, MCP-aware IDEs, or your own custom agents. Instead of handing an LLM raw shell access, you give it a small, well-typed, auditable toolset: list pods, diagnose pod health, fetch logs, inspect deployments, list Helm releases, and read node capacity. Everything is **read-only by default**, and any future write action is gated behind an explicit environment flag.

It runs over **stdio** out of the box (the default MCP transport), so a client can launch it directly, and it degrades gracefully when no kubeconfig is present — meaning it imports cleanly and its full test suite runs offline.

## The Problem It Solves

LLM agents are increasingly asked to help with operations: "Why is the checkout service crashing?", "What's our node utilization?", "Which Helm releases are out of date?". Answering those questions usually means giving the model a terminal — which is dangerous, unstructured, and impossible to audit.

This server flips that model. It provides **governed MCP tools** with:

- **Structured, typed inputs and JSON outputs** the model can reason about reliably.
- **Read-only defaults** so an agent cannot mutate a cluster by accident.
- **A single write gate** (`MCP_ALLOW_WRITE`) that fails closed.
- **Least-privilege boundaries** — the server can only do what its RBAC and the registered tools allow.

The result: agents get safe, predictable access to ops systems without anyone handing them `kubectl exec`.

## Architecture

![Architecture](docs/architecture.png)

An **AI agent** speaks the Model Context Protocol to the server over **stdio** (default) or an optional **HTTP** transport. The **FastMCP server** (`server/main.py`) holds the **tool registry** — each tool is a `@mcp.tool()` handler that delegates to a pure function in `tools/`. A central **safety gate** keeps writes disabled unless explicitly enabled. The tools reach downstream systems: the **Kubernetes API** via the official Python SDK, the **Helm CLI** via a sandboxed `subprocess` call, and a **pluggable cloud cost** source (currently a clearly-marked stub).

> The editable diagram source lives at [`docs/architecture.drawio`](docs/architecture.drawio) — open it with [diagrams.net](https://app.diagrams.net) to modify.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.11 |
| Agent protocol | Model Context Protocol (official `mcp` Python SDK, `FastMCP`) |
| Default transport | stdio (HTTP optional via FastAPI/uvicorn) |
| Kubernetes access | Kubernetes Python SDK (`kubernetes`) |
| Helm access | `helm` CLI via guarded `subprocess` |
| Testing | pytest (fully offline, mocked clients) |
| Linting | ruff |
| Packaging / runtime | pyproject.toml, Docker |
| CI | GitHub Actions |

## Repository Structure

```text
mcp-devops-server/
├── server/
│   ├── __init__.py
│   ├── config.py            # env-driven settings + MCP_ALLOW_WRITE gate
│   └── main.py              # FastMCP server + tool registry (entrypoint)
├── tools/
│   ├── __init__.py
│   ├── k8s_client.py        # lazy, failure-tolerant k8s client factory
│   ├── pods.py              # list_pods, pod_health, get_pod_logs
│   ├── deployments.py       # list_deployments, describe_deployment
│   ├── nodes.py             # node_capacity (allocatable vs requests)
│   ├── helm.py              # list_helm_releases (subprocess, guarded)
│   └── cloud_cost.py        # cloud_cost_summary (clearly-marked stub)
├── tests/
│   ├── __init__.py
│   ├── conftest.py          # offline fakes for the k8s SDK objects
│   ├── test_pods.py
│   ├── test_deployments_nodes.py
│   └── test_helm_cost.py
├── docs/
│   └── architecture.drawio  # editable architecture diagram source
├── examples/
│   └── claude_desktop_config.json
├── .github/workflows/ci.yml
├── Dockerfile
├── requirements.txt
├── pyproject.toml
├── .gitignore
├── LICENSE
└── README.md
```

## Prerequisites

- **Python 3.11+**
- A **kubeconfig** (optional — the server runs and tests pass without one; cluster tools simply report that no configuration was found)
- **Claude Desktop** or any other MCP client
- Optionally, the **`helm`** CLI on `PATH` for `list_helm_releases`

## Quickstart

```bash
# 1. Clone and enter the repo
git clone https://github.com/suryaanandan1995-dotcom/mcp-devops-server.git
cd mcp-devops-server

# 2. Create a virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the server over stdio (the default MCP transport)
python -m server.main
```

The process speaks MCP over stdio and waits for a client to connect.

### Wire it into Claude Desktop

Add this to your Claude Desktop config (`claude_desktop_config.json`). The same snippet lives in [`examples/claude_desktop_config.json`](examples/claude_desktop_config.json):

```json
{
  "mcpServers": {
    "devops": {
      "command": "python",
      "args": ["-m", "server.main"],
      "cwd": "/absolute/path/to/mcp-devops-server",
      "env": {
        "KUBECONFIG": "/absolute/path/to/.kube/config",
        "MCP_DEFAULT_NAMESPACE": "default",
        "MCP_ALLOW_WRITE": "false"
      }
    }
  }
}
```

Restart Claude Desktop and the DevOps tools will appear in the client.

## Available Tools

| Tool | Description | Access |
|------|-------------|--------|
| `list_pods` | List pods in a namespace with phase, node, and restart counts | Read |
| `pod_health` | Summarize unhealthy pods (CrashLoopBackOff, high restarts, not-ready) | Read |
| `get_pod_logs` | Fetch the most recent log lines for a pod (tail capped) | Read |
| `list_deployments` | List Deployments with desired vs. ready replica counts | Read |
| `describe_deployment` | Detailed view of one Deployment (images, resources, conditions) | Read |
| `list_helm_releases` | List Helm releases via `helm list -o json` (sandboxed subprocess) | Read |
| `node_capacity` | CPU/memory allocatable vs. summed pod requests per node | Read |
| `cloud_cost_summary` | **Stub** — illustrative cloud cost breakdown (no real billing API) | Read |

All shipped tools are read-only. Mutating tools (none yet) must pass the `require_write_enabled()` gate in `server/main.py`.

## Security

- **Read-only by default.** Every tool that ships today only reads state.
- **Write gate that fails closed.** `MCP_ALLOW_WRITE` defaults to `false`. The central `require_write_enabled()` helper refuses any mutating action unless the flag is explicitly set to `true`, so new write tools cannot accidentally ship unguarded.
- **No shell injection.** `list_helm_releases` builds an argument list (never a shell string), pins the `helm` binary, and enforces a timeout.
- **Bounded outputs.** Log tails are capped (`MCP_MAX_LOG_TAIL`) so a tool call cannot return unbounded data.
- **Least-privilege RBAC.** Run the server with a Kubernetes ServiceAccount bound only to `get`/`list`/`watch` on the resources the tools touch (pods, pods/log, deployments, nodes). Do not grant `create`, `update`, `delete`, or `exec`.
- **No secrets in the image.** The Dockerfile bakes in no credentials and runs as a non-root user; kubeconfigs and cloud creds are mounted/injected at runtime and `.gitignore`d.

## CI/CD

GitHub Actions runs on every push and pull request to `main` ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

1. Checkout (`actions/checkout@v4`)
2. Set up Python 3.11 (`actions/setup-python@v5`)
3. `pip install -r requirements.txt`
4. `ruff check .`
5. `pytest -q`

The workflow declares `permissions: contents: read` (least privilege). The full test suite is mocked and runs **offline** — no cluster, kubeconfig, or `helm` binary required.

## License

Released under the [MIT License](LICENSE).

## Author

**Surya A** — DevSecOps + AI Infrastructure Engineer

- Email: suryaanandan1995@gmail.com
- LinkedIn: https://www.linkedin.com/in/surya-devsecops/
