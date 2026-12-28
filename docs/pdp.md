# Personal Development Plan — Ampoule

## Individual — Ephemeral Sandbox Isolation & Orchestration for Agentic Code Execution

Autonomous AI coding agents rely on an automated tool loop (`generate -> execute -> observe -> fix`) to compile, test, and package generated code. Because the executed code comes from an LLM, the host treats every run as untrusted execution. Engineering teams must decide how to provision, isolate, bound, and clean up these ephemeral sandboxes while balancing competing pressures: kernel isolation strength, startup latency, host CPU and memory cost, crash recovery, and the effort required to implement and operate the infrastructure.

In this second personal experiment, I will build **Ampoule**, an extensible benchmarking platform based on the sandbox layer of my *Architect* AI code-generation service. My first comparison will measure what changes when the same build runs under two Docker policies. The platform should make it possible to repeat the experiment with Kubernetes Jobs and VM-backed runtimes while preserving the original measurements.

---

## What are you going to do?

**Research question.** How much can single-host Docker hardening improve containment and recovery for Architect, and what does it cost in latency and operational effort?

My first decision is whether to adopt a hardened local runner. The [research and design proposal](cycles/01-research-and-design.md) defines how to establish a baseline and compare it with the hardened profile. Cluster and VM options extend that investigation.

- **Version A — Default Docker.** Reproduce the current Architect session lifecycle as the reference for comparison.
- **Version B — Hardened Docker.** Bound resource use, restrict privileges and connectivity, enforce deadlines and recover abandoned sessions on one host.
- **Version C — Kubernetes Jobs.** Evaluate whether cluster-managed scheduling, isolation policies and automatic cleanup justify their operational cost.
- **Version D — MicroVM & Hypervisor Isolation (`Kata Containers` & `Firecracker/E2B`):** Hypervisor-isolated runtimes from [ai_service_research.md](ai_service_research.md) evaluated behind the same `SandboxManager` contract. I will test **Kata Containers** (as a microVM-backed container/Kubernetes runtime) and **Firecracker MicroVMs** (via a managed `E2B` adapter or Linux KVM runner). I will also document why **WASM/WASI** from the research is excluded after Cycle 1 screening due to toolchain gaps for full Java/Gradle and native Python builds.
- **Benchmark engine.** Repeat the same builds, bounded resource demands, delays and coordinator failure scenarios across runtime profiles.
- **Runtime observation.** Record configuration and resource use, then check whether each workspace still exists after cleanup or a coordinator failure.
- **Reporting.** Preserve individual measurements and failures alongside summaries so readers can trace a comparison back to its source.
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
- **Containment.** Assess resource, privilege, network and execution boundaries separately. Distinguish observed behaviour from configuration and untested assumptions.
- **Orphan rate.** Measure the fraction of sessions still present at a specified time after coordinator failure.
- **Resource Footprint (RAM & CPU):** Baseline idle memory and CPU consumed by each runtime's control plane (Docker daemon, local Kubernetes cluster, or Kata/MicroVM stack) plus per-sandbox resource delta under load.
- **Setup & Implementation Hardness:** Engineering effort needed to adopt and maintain each approach, measured through adapter and manifest code size, host/kernel prerequisites (such as KVM or local cluster tooling), configuration friction, and CI setup complexity.
- **Operational Maintainability:** Ongoing upkeep for image caching, resource quotas, cleanup policies, and external API credentials.

---

## Designing

- *(LO1 – Software Engineering, LO3 – Software Maintenance)*

- **Unified `SandboxManager` Interface:** A Strategy/Adapter boundary decoupling agent or benchmark callers from concrete sandbox runtimes so engines swap without caller changes.
- **Deterministic Chaos Workloads:** Static, reproducible payloads under `workloads/` rather than live LLM calls inside benchmark loops, eliminating network jitter and API rate-limit noise.
- **Runtime policies.** Compare which responsibilities belong to the application, the container runtime and the orchestration platform.
- **Separation of responsibilities.** The engine controls trial order and timing. A runtime observer collects platform-specific measurements. The report generator calculates summaries from trial records. See the [architecture diagram and design rationale](cycles/01-research-and-design.md#proposed-architecture-and-design-rationale).

---

## Realizing

- *(LO2 – Software Quality, LO3 – Software Maintenance)*

- Implement and maintain `DockerManager`, `HardenedDockerManager`, `K8sJobManager`, and the MicroVM/Kata runner(s) in Python managed with `uv`.
- Expand the shared `pytest` contract suite (`tests/`) with `-W error::ResourceWarning` and `try ... finally` cleanup guards so every `SandboxManager` runtime satisfies identical lifecycle behavior.
- Extend the starter GitHub Actions CI pipeline (`.github/workflows/ci.yml` running `ruff` and unit `pytest`) with manifest validation and container checks in Cycle 4.
- Provide a command-line interface (CLI) for running a named scenario with a specified runtime profile, image and repetition count.
- Save versioned JSON reports with the configuration, image digest, environment, tool versions, raw trials and summaries. Derive CSV exports and comparison charts from those records.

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
- Keep the web dashboard and live LangGraph demo optional. The CLI and saved reports must support the complete comparison on their own.
- Log progress, technical trade-offs, and self-reflections in FeedPulse and Portflow at the end of each cycle.

---

## How are you going to do it?

I will execute the experiment across five structured cycles:

- **Cycle 1 — Research, Threat Model & Platform Design**
  - **Focus & Method (Library):** Screen all four execution environments from [ai_service_research.md](ai_service_research.md) (Docker containers, Kata Containers, Firecracker MicroVMs, and why WASM/WASI is excluded for general build toolchains). Define threat vectors, crash scenarios, and all six evaluation metrics, including setup hardness and resource consumption.
  - **Deliverable.** A [research and design proposal](cycles/01-research-and-design.md) covering alternatives, the threat model, measurement criteria and the proposed architecture.

- **Cycle 2 — Benchmark Platform & Docker Baseline**
  - **Focus & Method (Workshop & Lab).** Connect the CLI, benchmark engine, Docker observer and JSON reporting to the existing Docker adapter. Run shared contract tests and deterministic workloads. Compare normal cleanup with coordinator loss and record latency, resource use and setup effort.
  - **Deliverable.** A repeatable CLI experiment, contract tests, raw trial records and a baseline report documenting failure modes and measurement limitations.

- **Cycle 3 — Hardened Docker & Orphan Reaper**
  - **Focus & Method (Workshop & Lab):** Implement a restricted Docker profile and automatic recovery. Repeat the baseline protocol, check compatibility and measure overhead.
  - **Deliverable:** Hardened Docker runner passing containment and leak checks, plus comparative baseline vs. hardened metrics.

- **Cycle 4 — Kubernetes Ephemeral Jobs, Kata / MicroVMs & CI**
  - **Focus & Method (Lab):** Compare cluster-managed execution with a VM-backed option where supported. Record deployment prerequisites, control-plane costs and CI changes.
  - **Deliverable:** Working Kubernetes and MicroVM/Kata runners, YAML manifests, setup/resource logs, and green CI pipeline.

- **Cycle 5 — Cross-Engine Benchmarking, ADR & Portfolio Delivery**
  - **Focus & Method (Lab & Advice).** Compare latency, containment, recovery, resource use and implementation effort across the evaluated runtimes. Use the findings to write the LO4 ADR for *Architect*. An optional web dashboard could display saved runs side by side using the same data as the portfolio charts.
  - **Deliverable:** Benchmark dataset and charts, final ADR (`LO4`), and complete portfolio evidence package.

---

## What expertise do you need?

- Python packaging, linting, and contract testing (`uv`, `pytest`, `ruff`, `ResourceWarning` tracking)
- Container runtime internals and Docker SDK (Linux cgroups, namespaces, capabilities, network isolation, orphan cleanup)
- Kubernetes workload orchestration (`Job`, `Pod`, `ResourceQuota`, `NetworkPolicy`, `securityContext`, `RuntimeClass`)
- MicroVM and hypervisor isolation concepts (Kata Containers runtime architecture, Firecracker MicroVMs, managed `E2B` API)
- Empirical benchmarking and fault injection (cold-start profiling, RSS/CPU measurement, `SIGKILL` crash testing, setup-effort tracking)
- Technical advising (writing structured Architectural Decision Records grounded in reproducible trade-offs)
