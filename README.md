# Ampoule

> **Ephemeral Sandbox Isolation & Orchestration Benchmark for Agentic Code Execution**  
> Comparing naive Docker execution against hardened containers and Kubernetes Ephemeral Jobs under hostile workloads and process crashes.

---

## Overview

Autonomous AI coding agents rely on a tool-use loop (`generate -> execute -> observe -> fix`) to compile, test, and package generated projects. Executing LLM-generated code is inherently **untrusted code execution**: infinite loops, memory bombs, fork bombs, unrestricted network egress, and mid-run worker crashes can hang pipelines, exhaust host resources, or leave orphaned "zombie" containers running indefinitely.

**Ampoule** (named after a single-use sealed glass capsule: fill, test, extract result, destroy) is an empirical infrastructure benchmark comparing three ephemeral sandbox runtimes behind a unified `SandboxManager` contract:

1. **Docker Baseline (`DockerManager`):** Ported directly from the initial *Architect* AI service implementation—unbounded container execution without resource quotas, execution timeouts, or orphan cleanup.
2. **Hardened Docker (`HardenedDockerManager`):** Isolated local containers enforcing `mem_limit`, `nano_cpus`, `pids_limit`, `network_mode='none'`, `cap_drop=['ALL']`, strict command timeouts, and an orphan container reaper.
3. **Kubernetes Ephemeral Jobs (`K8sJobManager`):** Declarative pod-per-execution sandboxes managed by Kubernetes (`activeDeadlineSeconds`, `ttlSecondsAfterFinished`, `resources.limits`, and non-root `securityContext`).

Full personal development plan, learning outcomes, and research cycle details can be found in [docs/pdp.md](docs/pdp.md).

---

## Architecture

The benchmark separates **orchestration** (deterministic workloads or an optional LangGraph agent) from **sandbox execution** via the `SandboxManager` abstract interface:

```text
           +---------------------------------------------------+
           |   Benchmark Harness / Optional LangGraph Agent    |
           |  - Deterministic Workloads (Normal & Hostile)     |
           |  - Optional E2E Agent Loop (RunnableConfig)       |
           +-------------------------+-------------------------+
                                     |
                           [ SandboxManager ABC ]
                      (Unified Lifecycle Contract)
                                     |
          +--------------------------+--------------------------+
          |                          |                          |
          v                          v                          v
+--------------------+    +--------------------+    +--------------------+
|  Docker Baseline   |    |  Hardened Docker   |    |  Kubernetes Jobs   |
|  (Architect v1)    |    |  (Cgroups/No-Net)  |    |  (K3s/Kind/Minikube)|
|  - No limits       |    |  - mem/cpu/pids    |    |  - Pod isolation   |
|  - No timeout      |    |  - cap_drop=['ALL']|    |  - TTL auto-clean  |
|  - Zombie leaks    |    |  - Timeout/Reaper  |    |  - ResourceQuota   |
+--------------------+    +--------------------+    +--------------------+
```

### `SandboxManager` Contract

Every runtime implements the exact same lifecycle interface (ported from `Architect/ai/sandbox/manager.py`):

| Method | Role |
| :--- | :--- |
| `create_session()` | Provision an isolated sandbox environment and return `session_id`. |
| `write_file(session_id, path, content)` | Inject generated source files into the sandbox workspace (`/app`). |
| `execute(session_id, cmd)` | Run build/test commands inside the sandbox and return `(exit_code, output)`. |
| `read_file(session_id, path)` | Inspect generated artifacts or logs inside the sandbox. |
| `get_archive(session_id, path)` | Extract the verified build output as `.tar.gz` bytes. |
| `destroy(session_id)` | Tear down the sandbox and guarantee zero leftover resources. |

---

## Chaos & Benchmark Scenarios

| Scenario | Payload Type | What It Measures |
| :--- | :--- | :--- |
| **`normal_build`** | Minimal Java/Gradle or Python project | Cold-start latency (ms), execution overhead, and teardown speed. |
| **`infinite_loop_hang`** | `while True: pass` | Whether `execute()` enforces a deterministic timeout instead of blocking the worker forever. |
| **`memory_bomb_oom`** | Unbounded RAM allocation | Whether `OOMKilled` is contained inside the sandbox without crashing the host/worker. |
| **`fork_bomb`** | Recursive process spawning | Whether `pids_limit` prevents host PID table exhaustion. |
| **`network_egress`** | Outbound HTTP/DNS probe | Whether `network_mode='none'` / Kubernetes `NetworkPolicy` blocks unauthorized exfiltration. |
| **`coordinator_sigkill`** | Kill Python runner mid-session | Orphaned/zombie container count left behind and automatic TTL/reaper cleanup. |

---

## Prerequisites

- **Python:** 3.12+ (managed via `uv`)
- **Package Manager:** [`uv`](https://docs.astral.sh/uv/)
- **Docker:** Local Docker daemon for `DockerManager` and `HardenedDockerManager`
- **Local Kubernetes (Cycle 4+):** `kind`, `k3s`, or `minikube` + `kubectl` for `K8sJobManager`

---

## Getting Started

```bash
# Clone the repository
git clone https://github.com/eucaliptuskoala/ampoule.git
cd ampoule

# Sync Python dependencies
uv sync

# Run unit & contract tests
uv run pytest -v

# Run static analysis
uv run ruff check .
```

---

## Key Documentation

- [Personal Development Plan (PDP)](docs/pdp.md) — Research goals, HBO-i Learning Outcomes alignment, and 5-cycle roadmap.
- [Agent Guidelines](AGENTS.md) — Coding standards, `uv` usage, and architectural rules.
- [Porting Guide from Architect](docs/porting-from-architect.md) — Exact modules ported from `Architect/ai/` and the baseline vulnerabilities under study.
