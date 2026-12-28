# Cycle 2 — Benchmark platform and Docker baseline

**13 December 2026 · Workshop and Lab · Software Engineering (LO1), Software Quality (LO2), Software Maintenance (LO3)**

The original Python baseline covers lifecycle, delays and recovery. The [Solen Java extension](#solen-java-extension) evaluates the build path separately.

## Decision for Architect

Architect can complete a small offline build and remove the workspace when its coordinator finishes normally. **All 20 normal sessions disappeared after explicit removal. In all three interrupted sessions, Docker still knew about the container two seconds after the coordinator died.** The observer then requested cleanup and verified removal. These outcomes explain how a benchmark can report 23 successful trials while exposing a recovery gap.

The first priority for the hardened runner is recovery independent of the coordinator. A second priority is enforcing command deadlines inside the manager. The baseline provides a performance reference for evaluating those changes on one machine. It cannot establish readiness for multi-tenant deployment.

[Research protocol](01-research-and-design.md) · [Run summary](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/report.json) · [Individual trials](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/samples.json) · [Independent calculation check](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/validate.py)

## Research question and method

How does Architect's existing Docker sandbox behave during ordinary execution and after coordinator loss? Which limitations justify hardening?

The **Workshop** phase turned the existing Docker adapter into a repeatable experiment. The **Lab** phase held the image and workload constant, repeated each normal session in a fresh container and introduced a separate coordinator failure. The following hypotheses connect the observations to decisions.

| Hypothesis | Evidence | Assessment |
| --- | --- | --- |
| H1. The workspace supports the shared contract. | The Docker contract test passed. Both builds returned the expected completion message in 20/20 trials and each final checksum matched. | Supported for the tested operations. |
| H2. The first build takes longer. | All 20 paired differences were positive. | Supported for this workload and ordering. |
| H3. The adapter supplies no explicit CPU, memory or process ceiling. | The creation arguments and all 23 configuration records agree. | Supported at the adapter level. |
| H4. The manager supplies no per-command deadline. | The execution path delegates directly to Docker. Only the wrapped delay returned 124. | Supported by code inspection. The short delay alone cannot rule out a longer timeout. |
| H5. Explicit cleanup removes normal sessions. | 20/20 IDs absent after removal. | Supported on this machine. |
| H6. A session can outlive its coordinator. | 3/3 IDs present at two seconds. | Supported within the observation window. |

## Benchmark methodology and validation

### Where the scenarios came from

The [Architect porting review](../porting-from-architect.md) identifies three risks in the existing adapter. Each motivates a different kind of evidence. A code review can reveal a missing setting, while a runtime observation can show its consequences within a defined window.

| Engineering question | Basis | Check and interpretation |
| --- | --- | --- |
| Can a build produce a usable result? | [Sandbox contract](../../sandbox/manager.py) and Architect's Java use case | Exercise file operations and command status. Check the Python digest and the Java timeline against fixed expectations. |
| Does a repeated invocation cost the same as the first? | Agent retries and [llm-sandbox's benchmark design](https://github.com/vndee/llm-sandbox/blob/main/benchmarks/README.md) | Compare two invocations within each workspace. A clean rebuild leaves some caches warm. No source edit is simulated. |
| Which restrictions are explicit? | [Container creation arguments](../../sandbox/docker_manager.py) and [Docker resource controls](https://docs.docker.com/engine/containers/resource_constraints/) | Compare Docker configuration with process status. These readings cannot establish containment under pressure. |
| Who supplies the deadline? | Direct delegation to Docker and [GNU timeout semantics](https://manpages.debian.org/bookworm/coreutils/timeout.1.en.html) | Compare an ordinary delay with a shorter wrapper deadline. Inspect the adapter separately for manager enforcement. |
| Can a workspace outlive its owner? | [Detached container lifecycle](https://docs.docker.com/engine/containers/run/#foreground-and-background) and explicit application cleanup | Query each ID after normal removal and before observer intervention after coordinator loss. |

These are custom checks for Architect. The external references describe mechanisms and measurement practices. They do not certify the local benchmark or prescribe its thresholds.

### Why use two workloads?

The [synthetic Python workload](../../workloads/build.py) compiles a short expression without executing the resulting code object. Hashing eight MiB of identical bytes and writing a known digest exercises bounded computation and file output. Eight MiB is a convenient fixed input size with no empirical claim about typical builds. Only the final file is checked, so a correct second invocation could mask an incorrect first file.

The [Solen workload](../../workloads/java/solen-timeline/README.md) addresses a different question. Can the sandbox compile several related Java classes, produce an executable JAR and preserve a domain rule? The original [timeline builder](https://github.com/eucaliptuskoala/solen/blob/161e2c195c5e9ef6d094d2a6e023d6b7f7349119/backend/src/main/java/org/solen/business/checkin/CheckInTimelineBuilder.java) corrects stored streaks when a gap exceeds a practice's threshold. Interleaved records check that a different practice cannot conceal a gap. Equality preserves the stored value. A larger gap resets it to one. The harness compares both JAR outputs to a hand-written [five-row reference](../../workloads/java/solen-timeline/expected.csv).

This adaptation removes Spring wiring, database access and third-party dependencies to make offline execution feasible. It covers the Java packaging workflow while leaving dependency downloads, annotation processing and a full Spring Boot build outside the study. The Python and Java images differ. Each workload needs its own reference when comparing Docker policies.

### Measurement boundaries and parameter choices

A trial is one fresh workspace, including setup and verified cleanup. Two builds in a workspace form a pair. Forty executions therefore yield twenty fresh workspace starts, with possible shared host-cache effects. The [timer](../../benchmarks/scenarios.py) uses [Python perf_counter](https://docs.python.org/3.12/library/time.html#time.perf_counter) because elapsed time includes waiting for the Docker API. On this Mac both perf_counter and monotonic use mach_absolute_time. Switching between them would keep the same clock source. Values are recorded in milliseconds to three decimal places. Clock resolution does not describe scheduling noise.

- **20 trials.** A local time budget allows repeated observations and paired differences. This exploratory sample has no power calculation. Inclusive p95 lies between the two largest observations and is sensitive to individual runs.
- **Three crash trials and a two-second observation.** Repeating the failure checks whether it can recur within a short, fixed window. It gives little information about long-term recovery or incident frequency.
- **300 ms delay and 100 ms deadline.** These short, finite values create a clear ordering while allowing an unwrapped command to finish safely. They are control inputs, unrelated to an acceptable Gradle deadline.
- **20% startup review threshold and 60-second recovery target.** These provisional engineering criteria flag a potential regression and bound the next recovery experiment. Neither is a measured user requirement. The proposed 256 MiB budget also needs a JVM compatibility check before adoption.

## How the original Python run works

The [CLI](../../benchmarks/cli.py) resolves a cached image and connects the [benchmark engine](../../benchmarks/engine.py) to the [Docker adapter](../../sandbox/docker_manager.py) and [observer](../../benchmarks/observer.py). The engine controls the order of operations. The adapter performs them through the [shared contract](../../sandbox/manager.py). A separate lookup checks what Docker still knows about each ID.

1. **Prepare.** Start a fresh container, wait for the workspace and record its configuration. Upload the [offline build](../../workloads/build.py) outside the execution timers.
2. **Measure.** Read resource counters, run the same program twice and read the counters again. Each invocation starts a new Python process, compiles a short source string, hashes 8 MiB of fixed data and writes a result file. The [scenario](../../benchmarks/scenarios.py) checks the final file against a known SHA-256 digest.
3. **Inspect.** Run the [process status probe](../../workloads/isolation.py) and [delay controls](../../workloads/delays.py) after the build measurements.
4. **Clean up.** Attempt removal in a finally block. Verify absence by ID. Stop the series if removal cannot be confirmed.
5. **Report.** The [report generator](../../benchmarks/reports.py) preserves raw trials and errors. Only successful normal trials contribute to latency statistics. Crash observations have a separate denominator.

### Coordinator failure

The parent creates a session so it retains the exact ID even if the child fails to initialise. The [disposable coordinator](../../benchmarks/baseline.py) connects to that session, verifies the working directory and signals readiness. The parent then kills only this child, waits two seconds and checks the ID before requesting removal.

This design covers coordinator loss after attachment while the child is idle. It leaves creation-time failures and interruption during a build untested. The observer checks existence, so a stopped container would also count as present. Automatic recovery after two seconds remains unknown because the experiment cleans up immediately after observation.

## Python experiment setup and validation

| Parameter | Value |
| --- | --- |
| Run | 2026-12-13T17-06-47-0743c3e0 |
| Runtime | Docker Desktop, Engine 29.10.1, aarch64 |
| Resources visible to Docker | 14 CPUs, 15.60 GiB memory |
| Host-side tools | Python 3.12.12, Docker SDK 7.2.0, uv |
| Design | 20 sequential fresh sessions, two builds each, then three separate crash trials |
| Timing | Monotonic wall clock, milliseconds, inclusive linear p95 |
| Inputs | Cached Python image pinned by digest, static workloads, no model calls |

The setup reused the existing SDK and required a running Docker daemon and a cached image. The [official amicontained release](https://github.com/genuinetools/amicontained/releases/tag/v0.4.9) offered a Linux AMD64 binary. For the ARM64 environment the narrower Linux process probe avoided emulation. No new Python dependency, custom image, stress generator or monitoring service was required. Setup time and daemon overhead were not measured.

**Validation.** All 30 tests passed with Docker integration enabled and resource warnings treated as errors. Ruff passed. The [contract tests](../../tests/test_baseline.py) exercise file transfer, archive retrieval, command status and repeated removal. [Failure tests](../../tests/test_engine.py) cover unavailable counters, incorrect delay controls, coordinator readiness timeout, observation order and unconfirmed cleanup. [Report tests](../../tests/test_reports.py) check that failed trials remain available without distorting latency summaries.

A second calculation from the raw records verified all nine metric groups, including the interpolated p95. A separate Docker inventory check including stopped containers found none of the 23 recorded IDs.

## Python baseline results

### Lifecycle and execution latency

![Median and p95 in milliseconds for workspace creation, first build, repeat build and removal](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/phases.svg)

| Phase | Median (ms) | p95 (ms) | Range (ms) |
| --- | ---: | ---: | ---: |
| Create through workspace readiness | 104.03 | 117.44 | 95.90–128.20 |
| First execution | 78.57 | 91.47 | 72.69–102.67 |
| Repeated execution | 38.02 | 45.00 | 31.73–48.53 |
| Explicit removal | 76.09 | 87.90 | 63.88–102.92 |

Startup excludes image download. Execution includes the Docker SDK call and output collection. Removal excludes the subsequent lookup. These phases omit other work such as file upload and observation, so adding their medians would not give end-to-end latency.

![Twenty pairs of first and repeated build times with each pair joined vertically](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/pairs.svg)

The median **within-session** difference was **40.21 ms**, calculated by subtracting the second time from the first in each pair before taking the median. A benchmark reporting only repeated builds would understate the cost of a single-use workspace. The fixed order and reuse of the output path leave filesystem caching and other warm-up effects unresolved. The result alone does not justify sharing workspaces between users.

### CPU and memory

| Container observation | Median | p95 |
| --- | ---: | ---: |
| CPU time across the two executions | 92.07 ms | 103.68 ms |
| Memory before the pair | 2.75 MiB | 9.05 MiB |
| Memory after the pair | 3.75 MiB | 10.58 MiB |

CPU time is the change in the container's cumulative CPU counter. Memory was sampled outside the running Python processes. These snapshots can miss the entire temporary 8 MiB allocation. They provide no defensible peak estimate for sizing a JVM or setting production memory limits.

### Configuration and effective state

Docker reported zero for `Memory`, `NanoCpus` and `CpuQuota`, and null for `PidsLimit`. The adapter supplies no explicit values for these controls. Docker Desktop and daemon defaults may still impose constraints. No exhaustion experiment was performed.

The containers used bridge networking with privileged mode off. Docker reported no explicit capability drops or extra security options. Inside all 20 regular sessions, the probe recorded matching nonzero effective and bounding masks (`00000000a80425fb`), `NoNewPrivs=0` and `Seccomp=2`. The [Linux field definitions](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) identify mode 2 as filtering. This illustrates why an empty list of explicit security options does not imply an absence of runtime protections. External connectivity and the detailed filter policy remain untested.

### Deadlines and recovery

The 300 ms delay returned 0 in all 20 normal sessions. Median caller time was 330.14 ms. With a 100 ms GNU timeout wrapper, all 20 returned 124 and median caller time was 135.53 ms. The caller observes execution overhead as well as the delay. The wrapper supplied the deadline and the benchmark did not independently verify termination of descendant processes.

In the crash trials, the observation at two seconds preceded manual intervention by the parent. The three observations demonstrate the failure mode, with too few trials to estimate its production frequency. The final **23/23** cleanup count includes the parent's intervention.

## Solen Java extension

**Can the same adapter handle a real Java compilation and produce a correct executable artifact offline?** A separate build-only series used 20 fresh Docker sessions and two clean Gradle builds per session. All 40 builds executed the compilation task. All 40 JAR invocations returned the expected timeline and all 20 containers were confirmed absent after cleanup. The Python results above remain a separate dataset.

[Run summary](../../results/solen-java/2026-12-13T18-05-52-e67cfe78/report.json) · [Raw trials](../../results/solen-java/2026-12-13T18-05-52-e67cfe78/samples.json) · [Validation script](../../results/solen-java/2026-12-13T18-05-52-e67cfe78/validate.py) · [Source checksums](../../results/solen-java/2026-12-13T18-05-52-e67cfe78/SHA256SUMS)

### Setup and controls

The [image recipe](../../images/solen.Dockerfile) copies Gradle 8.14.3 and JDK 17 into the same pinned Python base used for the earlier experiment. The [fixture](../../workloads/java/solen-timeline/README.md) contains four Java classes and uses only the built-in Java plugin. No remote dependencies are needed. Source upload and image preparation are outside the timers. The observer samples CPU and memory around both builds and both JAR runs combined.

Each invocation runs `gradle --offline --no-daemon --no-build-cache --console=plain clean jar` followed by `java -jar build/libs/solen-timeline.jar`. The [Gradle options](https://docs.gradle.org/current/userguide/command_line_interface.html) prevent reusable daemon and build-cache reuse. Cleaning removes previous build outputs. Gradle can still initialise a single-use JVM, and files in the session's Gradle home persist between invocations. The harness requires an executed `:compileJava` task and rejects skipped compilation. The Gradle timer includes startup, configuration, compilation and packaging.

Normal sessions retained Docker's bridge configuration. Gradle offline mode controls dependency resolution. A separate [integration test](../../tests/test_solen.py) disabled Docker networking and repeated the full pair in a fresh container. Both builds and timeline checks passed. This establishes offline feasibility for this fixture only. The build-only series did not repeat the Python crash or deadline experiments.

### Results and interpretation

| Operation | Median (ms) | p95 (ms) |
| --- | ---: | ---: |
| Workspace creation | 99.38 | 122.12 |
| First clean Gradle build | 2302.57 | 2336.04 |
| Repeated clean Gradle build | 2047.08 | 2085.04 |
| First JAR execution | 51.21 | 53.79 |
| Repeated JAR execution | 50.97 | 52.70 |
| Workspace removal | 86.40 | 90.56 |

![First and repeated clean Gradle builds for each of the 20 fresh sessions](../../results/solen-java/2026-12-13T18-05-52-e67cfe78/gradle-pairs.svg)

All 20 second builds finished sooner. The median paired saving was **252.65 ms**. Only 11 of 20 second JAR runs finished sooner, with a median paired saving of **0.29 ms**. For this fixture the measurable difference between invocations occurs mainly in the build phase. Fixed ordering and retained caches prevent attribution to any one optimisation.

The median cumulative CPU cost was 14.06 CPU seconds across the pair. Multiple threads can accrue CPU time concurrently on the 14 CPUs visible to Docker. A one-CPU policy could therefore affect elapsed build time substantially. The before/after memory snapshots miss the active JVM peak and cannot justify the proposed 256 MiB budget.

### Validity and reproduction

- **Internal validity.** Fresh workspaces isolate build outputs across trials. The second build always follows the first and host caches are shared.
- **Construct validity.** The clean build measures the complete Gradle command. Separate JAR timing includes JVM startup. Neither isolates the timeline algorithm's own runtime.
- **External validity.** This is an offline Java 17 project on ARM64 Docker Desktop. A full Solen backend, dependency downloads and concurrent agents would need new measurements.
- **Reliability.** The expanded suite passed 35 tests with both integration flags enabled. A separate calculation reproduced all nine metric groups from the raw records. The Git working tree had local changes. Each dataset has its own source manifest. The earlier Python manifest describes the pre-extension implementation.

From the repository root, follow the [image and run instructions](../../workloads/java/solen-timeline/README.md#run-from-the-ampoule-root). The original Python workload remains the default. The following checks work without Docker after dependencies are installed.

```sh
run=results/solen-java/2026-12-13T18-05-52-e67cfe78
uv run python "$run/validate.py"
shasum -a 256 -c "$run/SHA256SUMS"
```

## Recommendations for the hardened comparison

1. **Recovery.** Keep the two-second observation and add a 60-second target. Check that abandoned sessions disappear while an active control session survives. Record automatic recovery before fallback cleanup.
2. **Deadlines.** Repeat the finite delay without GNU timeout. Check process termination separately from the API return time.
3. **Containment and compatibility.** Compare configured limits with effective process state and bounded behaviour. Repeat the shared contract, including file access, and check offline dependency availability before restricting connectivity.
4. **Cost.** Alternate baseline and hardened trials with the same image and inputs. The provisional 20% startup review threshold corresponds to about 124.83 ms against this run. Recalculate it from the paired baseline when comparing profiles.

This single-machine sample is a reference for a local engineering decision. The small synthetic build, sequential order and limited tail sample leave Java/Gradle performance, concurrency and production isolation open.

## Python reproduction and audit trail

From the repository root, with Docker running and the exact image available locally, run the following commands. Each invocation creates a separate directory.

```sh
AMPOULE_DOCKER=1 uv run pytest -W error::ResourceWarning -v
uv run ruff check .
uv run python -m benchmarks.cli run --runtime docker --scenario all \
  --image python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 \
  --iterations 20 --crash-iterations 3 --output results/docker-baseline
```

The recorded Git revision had uncommitted changes. The original [checksum manifest](../../results/docker-baseline/2026-12-13T17-06-47-0743c3e0/SHA256SUMS) records the source files, dependency lock and raw JSON separately. To check the saved data without starting Docker, use the commands below. Source checksum differences are expected after implementation changes.

```sh
run=results/docker-baseline/2026-12-13T17-06-47-0743c3e0
uv run python "$run/validate.py"
shasum -a 256 -c "$run/SHA256SUMS"
```
