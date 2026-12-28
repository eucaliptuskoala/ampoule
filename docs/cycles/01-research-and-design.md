# Cycle 1 — What should Architect measure before changing its runner?

Architect creates disposable workspaces for generated code. A build can finish successfully while its container continues to consume resources. Conversely, a strict resource policy can interrupt a legitimate build. How can these trade-offs be evaluated on a single developer machine before changing the runner?

## Library research and selection

The available approaches differ in what they observe. A runtime can report the configuration it received, a process can report its effective permissions, and an external observer can check whether a workspace still exists. Each answers a different question about isolation.

The comparison considers three criteria for each option. What claim could the evidence support? How could that claim be checked? Would introducing the tool change the workload or the environment being measured?

### 1. How much does a short-lived workspace cost?

A single timer around a complete session captures the delay a user experiences. It also makes a slowdown hard to explain. A change in setup time could disappear behind a faster second build, especially if the benchmark reuses the same workspace more often than Architect does.

The [llm-sandbox benchmark methodology](https://github.com/vndee/llm-sandbox/blob/main/benchmarks/README.md) offers a way to separate those effects. Its authors document warm-up procedures, publish [experiment configurations and results](https://github.com/vndee/llm-sandbox/tree/main/benchmarks/results/expanded-20261016) and stop the suite when resource removal cannot be confirmed. These details make the assumptions behind the reported timings open to inspection.

Adopting the library itself would answer a broader question about replacing Architect's runner. For a comparison of Docker policies, keeping the existing adapter constant makes changes easier to interpret. Separate timings for workspace creation, the first build, a repeated build and removal would reveal which stage accounts for any difference.

### 2. What can Docker report from outside the workspace?

The manager's return value indicates whether a cleanup request appeared to succeed. A separate observer using Docker's [Python SDK](https://docker-py.readthedocs.io/en/stable/containers.html) can check the container ID before and after the request. Finding the active container first establishes that the observer is querying the correct session. A subsequent not-found response supports removal. A connection failure leaves the outcome unknown.

[Docker Inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) exposes the configuration associated with that container. [Docker Stats](https://docs.docker.com/reference/cli/docker/container/stats/) provides resource counters without adding a monitoring process to the build. Both depend on the same daemon, so agreement between them offers limited independent validation.

The difference between cumulative CPU readings estimates CPU time over an interval. Two memory readings can miss a short peak. Docker also documents differences in cache accounting between its CLI and API. Comparisons therefore require a consistent source and a clear distinction between container usage and Docker Desktop's overall footprint.

### 3. Do the configured restrictions reach the process?

Two options can supplement Docker Inspect. Linux exposes capability and seccomp fields through [process status records](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html). Reading those fields directly adds no dependency, but interpreting capability masks requires knowledge of their encoding.

[amicontained](https://github.com/genuinetools/amicontained) presents several of these observations in a readable report. Its [published releases](https://github.com/genuinetools/amicontained/releases) provide a version reference for reproduction. Compatibility with the ARM64 Docker Desktop environment remains an open question.

A useful validation would compare the report with Linux status fields under equivalent process permissions in each profile, outside the timed build. If only two fields matter, direct readings may suffice. A broader comparison across several profiles could justify the extra binary. Neither approach establishes how a real build behaves when a restriction takes effect.

### 4. Which workload can reveal the effect of a resource limit?

A small, deterministic offline build tests whether ordinary workspace operations still succeed. It might finish too quickly to exercise a resource limit. A sustained synthetic workload could make that boundary easier to observe, although its behaviour may differ substantially from a Gradle build.

The [stress-ng manual](https://manpages.debian.org/bookworm/stress-ng/stress-ng.1.en.html) describes resource-specific workloads and warns against treating operation counts as precise performance scores. Its potential role here is to generate a repeatable demand while Docker records resource use and the manager reports the outcome.

Such a test would require a verified resource boundary, a fixed duration and recorded tool versions and inputs. Keeping it separate from build timings avoids changing one profile's image solely to accommodate the load generator.

### 5. Who actually enforces a deadline?

A caller can stop waiting while a command continues to run. The API response time and the lifetime of the process therefore need separate observations.

[GNU timeout](https://manpages.debian.org/bookworm/coreutils/timeout.1.en.html) provides a reference case. A 300 ms delay should complete with exit code 0 when left alone. With a 100 ms deadline, the wrapper should return 124. An unexpected result in either case would call the measurement procedure into question.

The wrapper supplies its own deadline. Testing the manager's responsibility requires repeating the delay without that wrapper and verifying termination after the API returns.

### 6. What can an external security benchmark establish?

The [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker) provides a basis for reviewing configuration choices. [Docker Bench for Security](https://github.com/docker/docker-bench-security) automates a broader deployment review. The distinction matters when a developer needs to justify one restriction on a single build rather than assess an entire host.

At the time of review, the CIS catalogue listed Docker **1.9.1**, while the script's README cited **1.6.0**. Any automated finding would need to be matched to the relevant recommendation and edition. A host audit could inform a deployment review, but it cannot determine whether Architect's workspace contract survives a policy change.

The proposed memory budget and recovery deadline below are local engineering hypotheses. Their suitability depends on build compatibility and recovery behaviour. The protocol makes no CIS compliance claim.

### 7. When would a different research approach be useful?

**Evaluating the agent.** The UK AI Security Institute's [sandbox_escape_bench](https://github.com/UKGovernmentBEIS/sandbox_escape_bench) studies model behaviour in prepared environments. That approach fits a question about how an agent responds to its surroundings. Comparing infrastructure policies requires fixed commands so that a change in model behaviour cannot explain a difference between runs.

**Replacing the execution environment.** [awesome-sandbox](https://github.com/restyler/awesome-sandbox) is a starting point for finding alternatives. Inclusion in a catalogue provides no evidence of compatibility with Architect. For example, [Isolate](https://github.com/ioi/isolate) runs untrusted programs in a restricted Linux environment. Comparing it with Docker would first require checking whether it can reproduce Architect's file transfer, build and cleanup contract. The [initial research](../ai_service_research.md) discusses similar feasibility questions for Kata, Firecracker and WASI.

**Moving lifecycle management to Kubernetes.** The Kubernetes SIGs [Agent Sandbox project](https://github.com/kubernetes-sigs/agent-sandbox) supports warm pools. Allocating a ready workspace could reduce the wait for a user while shifting preparation costs to the cluster. A fair comparison would report allocation latency, fresh provisioning time and the cost of keeping unused workspaces ready.

**Checking a cluster deployment.** [kdigger](https://github.com/quarkslab/kdigger) examines the environment visible from a Kubernetes workload. [kube-bench](https://github.com/aquasecurity/kube-bench) checks cluster configuration against CIS guidance, while [Kubescape](https://github.com/kubescape/kubescape) supports broader configuration reviews across development and deployment. These tools become relevant once a cluster exists and the question concerns pod or cluster policy. They offer little evidence about cleanup by a local Docker coordinator.

## Threat model and benchmark matrix

The proposed experiment assumes a trusted coordinator, Docker daemon and local image. Generated commands may fail or overrun their deadlines. The main concerns are host availability, interference with neighbouring workloads and abandoned workspaces. All inputs are synthetic. A separate observer remains available if the coordinator stops.

1. **Incompatible workspace**
   - **Planned measurement** — Shared contract and two offline builds per session.
   - **Proposed acceptance criteria and controls** — All contract checks and builds succeed.

2. **Slow provisioning**
   - **Planned measurement** — Time creation through workspace readiness, execution and destruction separately.
   - **Proposed acceptance criteria and controls** — Investigate median startup regression above 20%, a provisional development budget.

3. **Excess resource use**
   - **Planned measurement** — Read Docker limits and CPU/memory snapshots around a bounded build.
   - **Proposed acceptance criteria and controls** — Trial 256 MiB, one CPU and 64 processes via `mem_limit`, `nano_cpus`, `pids_limit`. Verify effective limits before bounded tests. These are fixture settings, not JVM sizing.

4. **Excess permissions or connectivity**
   - **Planned measurement** — Record privilege, capability, security and network settings.
   - **Proposed acceptance criteria and controls** — Try `cap_drop=['ALL']`, `no-new-privileges` and `network_mode='none'`. Verify process state and local-only networking. Check offline dependency availability.

5. **Overdue command**
   - **Planned measurement** — Compare 300 ms sleep with a 100 ms GNU timeout control.
   - **Proposed acceptance criteria and controls** — Manager interrupts the same delay without a caller wrapper. Check termination separately from API return time.

6. **Coordinator loss**
   - **Planned measurement** — Kill only a disposable child after it reports its session ID. Check existence at 2 s in three trials.
   - **Proposed acceptance criteria and controls** — Preserve the 2 s observation and add a 60 s recovery target. No stale sessions at 60 s and no active session removed.

[Docker resource guidance](https://docs.docker.com/engine/containers/resource_constraints/) motivates avoiding exhaustion on an unrestricted baseline. No uncontrolled allocation, process storms or external traffic. Unmeasured boundaries remain open questions.

## Measurement rules

Run 20 sequential fresh containers from a cached image. Pin the same digest for comparison. Transfer the build outside the timers. Use a monotonic clock and inclusive linear percentiles. Keep every trial. Compare the same environment and alternate profiles in the final comparison to reduce drift. Three crash trials are diagnostic only.

Record prerequisites, changed files and ongoing operational duties. Separate container counters from daemon overhead. A local pass cannot establish kernel isolation or suitability for unrelated tenants.

## Proposed architecture and design rationale

A coordinator crash illustrates the main design constraint. The process that creates a workspace may disappear before it can record the outcome. A benchmark that relies on that process alone would lose the evidence needed to assess recovery. The proposed design separates the component that runs commands from the one that checks what remains.

### Architecture overview

The diagram shows the proposed responsibilities within one Python application. Solid arrows describe the initial command-line workflow. Dashed arrows show how a future dashboard could reuse it.

```mermaid
flowchart TD
    CLI["Command line"] --> Engine["Benchmark engine"]
    UI["Optional web dashboard"] -.-> API["Optional local API"]
    API -.-> Engine
    Engine -->|Selects inputs| Workloads["Static workloads"]
    Engine -->|Runs sessions| Manager["SandboxManager"]
    Manager --> Default["Default Docker"]
    Manager --> Hardened["Hardened Docker"]
    Engine -->|Checks session by ID| Observer["Docker observer"]
    Observer -->|Reads state and counters| Docker["Docker Engine"]
    Default --> Docker
    Hardened --> Docker
    Engine -->|Sends trial records| Report["Report generator"]
    Report --> Files["Versioned JSON reports"]
    API -.->|Reads saved runs| Files
```

### Runtime abstraction

Direct Docker SDK calls would keep a single experiment short. They would also tie each scenario to Docker's container objects. Architect already exposes a [SandboxManager contract](../../sandbox/manager.py) for creating sessions, executing commands, transferring files and releasing resources. Reusing that contract lets both Docker profiles run the same operations and share the same compatibility tests.

A future runtime would need to demonstrate the same workspace behaviour before its timings could enter the comparison. A faster startup has limited value if the runner cannot return the build artifact.

### Benchmark orchestration and workload management

A **workload** defines what runs inside the workspace. A **scenario** defines what happens around it. The same offline build could measure first execution in a fresh session or repeated execution in an existing one. Keeping the input fixed helps isolate the effect of reuse.

Individual scripts simplify early exploration, but each script would need consistent timing boundaries, error handling and cleanup. A shared benchmark engine can apply those rules to every scenario. Static inputs under `workloads/` keep live model variability outside the measurement loop. A dedicated load generator would only be necessary for questions that the ordinary build cannot answer.

### Runtime observation and recovery

Embedding monitoring in each manager would give it convenient access to runtime data, but would also make the manager responsible for confirming its own cleanup. A separate Docker observer can serve both profiles and keep Docker-specific counters out of the shared contract.

In the proposed coordinator-loss scenario, the parent process retains the session ID before the disposable coordinator stops. The observer checks that ID at the planned intervals. The parent records whether the workspace survived before attempting final cleanup. This ordering distinguishes automatic recovery from intervention by the benchmark itself. An unreachable daemon leaves the outcome unknown.

### Structured reporting and future interfaces

A relational database would simplify filtering across a large history of experiments. For a small number of local runs, a versioned JSON report can travel with the portfolio and remain readable without a running service. Each report should preserve the runtime profile, image digest, tool versions, scenario parameters, raw observations and summary statistics. Failed trials should remain visible alongside the number of successful trials used for latency calculations.

The CLI provides a reproducible way to start a run. A future dashboard could begin by reading saved reports through a local API. Readers could compare two profiles and inspect individual trials without rerunning the experiment. If interactive execution becomes useful, the API could invoke the same engine with predefined scenarios. The measurement rules would remain in one place.
