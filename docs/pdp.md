# Personal Development Plan — Ampoule

## Individual — Ephemeral Sandbox Isolation & Orchestration for Agentic Code Execution

Autonomous AI coding agents rely on an automated tool loop (`generate -> execute -> observe -> fix`) to compile, test, and package generated code. Because the executed code comes from an LLM, the host treats every run as untrusted execution. Engineering teams must decide how to provision, isolate, bound, and clean up these ephemeral sandboxes while balancing competing pressures: kernel isolation strength, startup latency, host CPU and memory cost, crash recovery, and the effort required to implement and operate the infrastructure.

In this second personal experiment (**Ampoule**), I extract the sandbox execution layer from my *Architect* AI code-generation service into a controlled benchmark harness. Behind a single `SandboxManager` contract, I compare **Default Docker**, **Hardened Docker**, **Kubernetes Ephemeral Jobs**, and **MicroVM / Kata isolation** across startup latency, blast-radius containment, crash cleanup, resource consumption, and implementation effort.

---

## What are you going to do?

I will build a Python benchmarking and orchestration harness centered around a shared `SandboxManager` contract:

- **Version A — Default Docker Baseline (`DockerManager`):** Standard Docker container execution ported from *Architect* (`docker.from_env().containers.run(...)` with `tail -f /dev/null`), serving as the low-friction baseline with minimal configuration.
- **Version B — Hardened Docker (`HardenedDockerManager`):** Single-host container execution adding cgroups limits (`mem_limit`, `nano_cpus`, `pids_limit`), `network_mode='none'`, `cap_drop=['ALL']`, `no-new-privileges`, deterministic `exec` timeouts, and an orphan container reaper.
- **Version C — Kubernetes Ephemeral Jobs (`K8sJobManager`):** Declarative Pod-per-session sandboxes running in a local cluster (`kind` or `k3s`) with `ResourceQuota`, `activeDeadlineSeconds`, non-root `securityContext`, `NetworkPolicy`, `ttlSecondsAfterFinished`, and configurable `RuntimeClass` support.
- **Version D — MicroVM & Hypervisor Isolation (`Kata Containers` & `Firecracker/E2B`):** Hypervisor-isolated runtimes from [ai_service_research.md](ai_service_research.md) evaluated behind the same `SandboxManager` contract. I will test **Kata Containers** (as a microVM-backed container/Kubernetes runtime) and **Firecracker MicroVMs** (via a managed `E2B` adapter or Linux KVM runner). I will also document why **WASM/WASI** from the research is excluded after Cycle 1 screening due to toolchain gaps for full Java/Gradle and native Python builds.
- **Chaos & Benchmark Harness:** A deterministic suite of normal and hostile workloads (`normal_build`, `infinite_loop_hang`, `memory_bomb_oom`, `fork_bomb`, `network_egress`, and `coordinator_sigkill`) measuring cold-start and teardown latency, containment outcomes, orphaned sandbox leaks, host and control-plane resource consumption, and setup complexity.
- **Optional E2E Integration:** Plug the LangGraph codegen workflow ported from *Architect* into `SandboxManager` via `RunnableConfig` to confirm drop-in runtime switching without changing agent orchestration logic.

→ Learning Outcomes: Software Engineering (LO1), Software Quality (LO2), **Software Maintenance / SE Delivery (LO3)**, **Professional Standard / Advising (LO4)**, **Personal Leadership (LO5)**.

---

## Why is this relevant for you?

In Assessment 1 & 2 (*Layover*), I achieved **`b/p` (Beginning/Proficient)** in Software Engineering (LO1) and Software Quality (LO2), and **`b` (Beginning)** in SE Delivery/Operations (LO3), Professional Standard (LO4), and Personal Leadership (LO5).

To reach **Proficient** across all five Learning Outcomes by the final assessment, this experiment focuses on **infrastructure operations, isolation trade-offs, lifecycle maintenance (LO3)**, and **evidence-based architectural advising (LO4)**:

1. **Real Product Decision for *Architect*:** *Architect* currently runs generated Java/Gradle projects in basic Docker containers. Before moving it to a multi-tenant environment, I need empirical measurements comparing default Docker, hardened Docker, Kubernetes Jobs, Kata Containers, and MicroVMs across containment guarantees, resource overhead, and implementation hardness.
2. **LO5 Feedback Integration:** Following my assessor's feedback (*"try to be a more outspoken about your personal skills and assessment of yourself"*), I take ownership of the problem scope, define my own threat model and benchmark matrix, and articulate concrete architectural recommendations backed by measured data.

---

## Analyzing

- *(LO3 – Software Maintenance / Operations, LO4 – Professional Standard)*

Building on [ai_service_research.md](ai_service_research.md), I analyze the threat model, isolation boundaries, and operational failure modes across four execution environments: shared-kernel containers (Docker), microVM-backed containers (Kata Containers), dedicated MicroVMs (Firecracker / managed `E2B`), and WebAssembly (WASM/WASI).

Before running benchmarks, I define six measurable evaluation criteria:

- **Cold-start & Teardown Latency (ms):** Time from `create_session()` to a ready `/app` workspace, and time for `destroy()` to release the sandbox.
- **Blast-Radius Containment (Pass/Fail):** Whether `memory_bomb_oom`, `fork_bomb`, `infinite_loop_hang`, and `network_egress` payloads terminate inside the sandbox without degrading the host or hanging the runner, alongside kernel-boundary differences (shared kernel vs. hypervisor).
- **Orphan / Zombie Leak Rate (%):** Leftover containers, pods, or remote/VM sessions remaining after a simulated `SIGKILL` crash (`coordinator_sigkill`) of the Python runner.
- **Resource Footprint (RAM & CPU):** Baseline idle memory and CPU consumed by each runtime's control plane (Docker daemon, local Kubernetes cluster, or Kata/MicroVM stack) plus per-sandbox resource delta under load.
- **Setup & Implementation Hardness:** Engineering effort needed to adopt and maintain each approach, measured through adapter and manifest code size, host/kernel prerequisites (such as KVM or local cluster tooling), configuration friction, and CI setup complexity.
- **Operational Maintainability:** Ongoing upkeep for image caching, resource quotas, cleanup policies, and external API credentials.

---

## Designing

- *(LO1 – Software Engineering, LO3 – Software Maintenance)*

- **Unified `SandboxManager` Interface:** A Strategy/Adapter boundary decoupling agent or benchmark callers from concrete sandbox runtimes so engines swap without caller changes.
- **Deterministic Chaos Workloads:** Static, reproducible payloads under `workloads/` rather than live LLM calls inside benchmark loops, eliminating network jitter and API rate-limit noise.
- **Isolation & Runtime Profiles:** Explicit Linux cgroups and capability-dropping profiles for Docker, declarative Kubernetes Job templates (`ttlSecondsAfterFinished`, `ResourceQuota`, `NetworkPolicy`, and pluggable `RuntimeClass` for `runc` vs. `kata`), and an adapter mapping MicroVM sessions onto `SandboxManager`.
- **Resource & Complexity Telemetry:** Standardized measurement hooks capturing idle vs. active RAM/CPU footprint and recording implementation effort (lines of code/config and local setup dependencies) per option.

---

## Realizing

- *(LO2 – Software Quality, LO3 – Software Maintenance)*

- Implement and maintain `DockerManager`, `HardenedDockerManager`, `K8sJobManager`, and the MicroVM/Kata runner(s) in Python managed with `uv`.
- Expand the shared `pytest` contract suite (`tests/`) with `-W error::ResourceWarning` and `try ... finally` cleanup guards so every `SandboxManager` runtime satisfies identical lifecycle behavior.
- Extend the starter GitHub Actions CI pipeline (`.github/workflows/ci.yml` running `ruff` and unit `pytest`) with manifest validation and container checks in Cycle 4.
- Execute the deterministic chaos and latency harness across all evaluated engines and export structured JSON/CSV metrics covering latency, containment, leaks, resource consumption, and implementation effort.

---

## Advising

- *(LO4 – Professional Standard)*

I will write an evidence-based **Architectural Decision Record (ADR)** grounded in the benchmark dataset and mapped onto the three-phase deployment progression in [ai_service_research.md](ai_service_research.md):

- **Local & Single-Node Tier:** When `DockerManager` or `HardenedDockerManager` provides enough isolation without cluster overhead.
- **Self-Hosted Multi-Tenant Tier (Phase 1 & 2):** When to pair containers with **Kata Containers** or move to **Kubernetes Ephemeral Jobs** (`runc` vs. `kata` `RuntimeClass`), weighing extra control-plane RAM and setup hardness against lifecycle guarantees.
- **Managed MicroVM Cloud Tier (Phase 3):** When dedicated Firecracker isolation (`E2B` or similar managed services) justifies external API cost and vendor coupling over maintaining self-hosted Kubernetes or hypervisors.
- **Adoption Path for *Architect*:** A step-by-step migration plan across these tiers without rewriting the LangGraph orchestration code.

---

## Managing & Control

- *(LO5 – Personal Leadership)*

- Keep the experiment within a ~35–40 hour budget in this dedicated `ampoule` repository, isolated from the *Architect* Java/UI codebase (see [porting-from-architect.md](porting-from-architect.md)).
- **Hardware & Scope Guardrail:** Bare-metal Firecracker and Kata Containers require Linux KVM / nested virtualization, which standard macOS Apple Silicon container setups do not expose out of the box. To respect the time budget, I will screen out WASM/WASI in Cycle 1 and benchmark Kata/MicroVM isolation pragmatically (Kata via a Linux VM or CI runner, and/or Firecracker via an `E2B` adapter) instead of building custom hypervisor tooling.
- Treat the live LangGraph E2E demo and any lightweight console UI as optional polish after core benchmarks and the ADR are complete.
- Log progress, technical trade-offs, and self-reflections in FeedPulse and Portflow at the end of each cycle.

---

## How are you going to do it?

I will execute the experiment across five structured cycles:

- **Cycle 1 — Threat Model, Research Alignment & Benchmark Matrix**
  - **Focus & Method (Library):** Screen all four execution environments from [ai_service_research.md](ai_service_research.md) (Docker containers, Kata Containers, Firecracker MicroVMs, and why WASM/WASI is excluded for general build toolchains). Define threat vectors, crash scenarios, and all six evaluation metrics, including setup hardness and resource consumption.
  - **Deliverable:** Updated research alignment, threat model, and benchmark specification.

- **Cycle 2 — Unified Contract, Baseline Verification & Chaos Workloads**
  - **Focus & Method (Workshop & Lab):** Build deterministic normal and hostile payloads in `workloads/`. Extend the already-ported `SandboxManager` and `DockerManager` baseline (`uv` + `pytest` contract suite) and record baseline latency, resource footprint, setup effort, and failure modes.
  - **Deliverable:** Reproducible chaos workload suite, contract tests, and documented baseline results.

- **Cycle 3 — Hardened Docker & Orphan Reaper**
  - **Focus & Method (Workshop & Lab):** Implement `HardenedDockerManager` (cgroups, `network_mode='none'`, `cap_drop=['ALL']`, `exec` timeouts, and an orphan container reaper). Measure setup effort and runtime resource impact against the baseline.
  - **Deliverable:** Hardened Docker runner passing containment and leak checks, plus comparative baseline vs. hardened metrics.

- **Cycle 4 — Kubernetes Ephemeral Jobs, Kata / MicroVMs & CI**
  - **Focus & Method (Lab):** Implement `K8sJobManager` (`kind`/`k3s`, `ResourceQuota`, `NetworkPolicy`, non-root `securityContext`, TTL cleanup, and `RuntimeClass` support). Evaluate **Kata Containers** (Linux VM or CI runner) and/or a **Firecracker/E2B** MicroVM adapter behind `SandboxManager`. Record setup hardness and control-plane resource footprint, and extend `.github/workflows/ci.yml`.
  - **Deliverable:** Working Kubernetes and MicroVM/Kata runners, YAML manifests, setup/resource logs, and green CI pipeline.

- **Cycle 5 — Cross-Engine Benchmarking, ADR & Portfolio Delivery**
  - **Focus & Method (Lab & Advice):** Run the full benchmark suite across all evaluated engines, generate comparison charts (latency, containment, leaks, resource consumption, and implementation effort), write the LO4 ADR aligned with *Architect*'s Phase 1–3 roadmap, and optionally run the live LangGraph E2E demo.
  - **Deliverable:** Benchmark dataset and charts, final ADR (`LO4`), and complete portfolio evidence package.

---

## What expertise do you need?

- Python packaging, linting, and contract testing (`uv`, `pytest`, `ruff`, `ResourceWarning` tracking)
- Container runtime internals and Docker SDK (Linux cgroups, namespaces, capabilities, network isolation, orphan cleanup)
- Kubernetes workload orchestration (`Job`, `Pod`, `ResourceQuota`, `NetworkPolicy`, `securityContext`, `RuntimeClass`)
- MicroVM and hypervisor isolation concepts (Kata Containers runtime architecture, Firecracker MicroVMs, managed `E2B` API)
- Empirical benchmarking and fault injection (cold-start profiling, RSS/CPU measurement, `SIGKILL` crash testing, setup-effort tracking)
- Technical advising (writing structured Architectural Decision Records grounded in reproducible trade-offs)
