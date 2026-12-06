# Porting Guide: From `Architect/ai/` to `Ampoule`

This guide documents which components should be ported from the *Architect* AI service (`andriii0/Architect`, branch `15-clean-up-ai-source-artifacts-packaging-and-test-coverage`) into the standalone **Ampoule** experiment, and which parts should be omitted.

---

## 1. What to Port (Core Reusables)

| Source Path in `Architect` | Target in `Ampoule` | Purpose |
| :--- | :--- | :--- |
| `ai/sandbox/manager.py` | `src/ampoule/sandbox/manager.py` | The `SandboxManager` ABC. Keep the interface intact so new runners remain 100% drop-in compatible with *Architect*. |
| `ai/sandbox/docker_manager.py` | `src/ampoule/sandbox/docker_baseline.py` | Serves as **Version A (Baseline)** to empirically demonstrate unbounded resource & zombie container risks. |
| `ai/utils/archive.py` | `src/ampoule/utils/archive.py` | Tar serialization helpers (`build_single_file_tar`, `extract_archive_member`, `normalize_sandbox_path`). |
| `ai/tests/test_sandbox.py` | `tests/test_sandbox_contract.py` | Expand into a parametrized contract test suite verifying every `SandboxManager` implementation. |

### Optional (Only for E2E Demo in Cycle 5)

- `ai/agent/graph.py`, `prompt.py`, `parser.py`, `state.py`
  Because `build_codegen_graph()` already reads `sb_manager = cfg.get('sb_manager')` from `RunnableConfig`, it can be plugged directly into any *Ampoule* runner to demonstrate a live LangGraph execution without touching the agent code.

---

## 2. What NOT to Port

Keep the experiment repository focused strictly on sandbox isolation and orchestration (LO3/LO4):

- `ai/api/` (FastAPI routes)
- `ai/db/` (SQLite job & archive repositories)
- `ai/worker/runtime.py` (background job queue & `.worker.lock`)
- `ai/services/` (`job_service.py`, `archive_store.py`, `saga.py`)
- `ai/core/model_factory.py` (unnecessary inside deterministic benchmarks)

---

## 3. Known Baseline Vulnerabilities to Benchmark

In `Architect/ai/sandbox/docker_manager.py`, the current implementation exhibits three concrete operational gaps that motivate this experiment:

1. **Missing Cgroup & Security Constraints:** `containers.run(...)` sets no `mem_limit`, `nano_cpus`, `pids_limit`, `network_mode='none'`, `cap_drop=['ALL']`, or `security_opt=['no-new-privileges']`.
2. **Unbounded Execution Time:** `container.exec_run(cmd, workdir='/app')` has no timeout parameter; an infinite loop in generated code blocks the caller thread indefinitely.
3. **Orphaned Container Leaks:** Containers run `tail -f /dev/null` in detached mode. If the Python process terminates via `SIGKILL` before `destroy(session_id)` runs, containers remain alive as zombies.
