# Ampoule

Ampoule measures the cost and behaviour of temporary workspaces for Architect's generated code.
The current runtime is **baseline Docker**. Cycle 1 defined the experiments and Cycle 2 implemented
the benchmark. Hardened Docker, automatic orphan recovery, Kubernetes and VM-backed runtimes are planned.

## Follow one run

A **run** is a series of **trials**. Each trial uses a fresh **session** (one container).
The **runtime** manages sessions. The **image** supplies the tools. The **scenario** selects checks.
The **workload** selects the default image and the program used by build checks.

1. [CLI](benchmarks/cli.py) resolves [configuration](benchmarks/models.py), prints the plan,
   looks up the cached image and pins its ID for the run.
2. [BenchmarkEngine](benchmarks/engine.py) schedules regular sessions first, then crash sessions.
   Each trial starts a container through [DockerManager](sandbox/docker_manager.py).
   A persistent main process keeps the workspace available across commands.
3. [DockerObserver](benchmarks/observer.py) reads configuration and counters from Docker.
   [Scenarios](benchmarks/scenarios.py) upload fixed [workloads](workloads/) into `/app` through
   [in-memory TAR files](utils/archive.py), time commands and validate their results.
4. The engine requests removal in `finally`, then checks the session ID independently.
   It records errors and continues only when Docker confirms absence.
5. [Reporting](benchmarks/reports.py) saves individual measurements and a statistical summary.

The optional [LangGraph agent](agent/graph.py) uses the same [SandboxManager contract](sandbox/manager.py).
Benchmark loops use deterministic inputs without model calls.

## Run from the repository root

Install uv and start Docker. The CLI requires cached images. For the original pinned Python image
and historical experiment parameters, see [Cycle 2](docs/cycles/02-docker-baseline.md).

```sh
uv sync
docker pull python:3.12-slim
uv run python -m benchmarks.cli run --help
uv run python -m benchmarks.cli run --scenario lifecycle --iterations 1
uv run python -m benchmarks.cli run --scenario all --iterations 2 --crash-iterations 1
```

For the [offline Java fixture](workloads/java/solen-timeline/README.md), prepare JDK 17 and Gradle first.

```sh
docker build --network=none -t ampoule-solen:8.14.3-jdk17 - < images/solen.Dockerfile
uv run python -m benchmarks.cli run --scenario build --workload solen-java --iterations 2
```

## Choose a scenario

Every session includes startup, configuration inspection, removal and verification.

| Scenario | Additional work per session |
| --- | --- |
| `lifecycle` | None. Only startup and removal are timed. |
| `build` | Run Python twice or build and execute the Solen JAR twice. |
| `isolation` | Read capabilities, NoNewPrivs and Seccomp from the Linux process. |
| `delay` | Compare a 300 ms sleep with the same command under a 100 ms GNU timeout. |
| `crash` | Kill a disposable [child coordinator](benchmarks/baseline.py) after readiness. Check container presence after two seconds, before parent cleanup. |
| `all` | Run build, isolation and delay in each regular session. Schedule crash sessions separately. |

Outside `build` and `all`, the workload only selects the default image. Use `--image` to override it.

- Regular scenarios default to 20 trials. Set `--iterations` to change the count.
- `--crash-iterations` appends crash sessions to any regular scenario. It defaults to 3 for
  `all` and 0 otherwise. An explicit 0 disables additional crashes.
- For `crash` alone, specify either count flag or neither (default 3). Passing both is an error.

For example, `--scenario build --iterations 3 --crash-iterations 2` now creates five sessions.
Earlier versions silently ignored the two additional crashes. The three build sessions execute
the selected program six times. Crash sessions do no builds.

## Read the results

Each completed run writes a unique directory under `--output` (default `results/`).
[Python results](results/docker-baseline/) and [Java results](results/solen-java/) also include
separately prepared validation scripts, manifests and charts.

- `samples.json` retains every attempted trial, including failed trials. Python keys
  `first_ms` and `warm_ms` denote first and repeat invocations. Java times Gradle and JAR separately.
- `report.json` records the environment, image, resolved counts, Git revision and summary.
  Median and inclusive p95 use successful regular trials. CPU is the difference in cumulative
  nanoseconds across a pair. Memory snapshots in bytes can miss the peak.
- `orphan_at_2s` describes presence before intervention. `removed` records final absence
  (true), continued presence (false) or uncertainty (null). A stopped container still counts as present.
  Unknown crash observations are excluded from the orphan rate and counted separately.

A workload failure with verified cleanup allows the next trial. Unconfirmed cleanup stops the series.
The CLI returns 1 for a report with failed trials and 2 for invalid arguments.
Results accumulate in memory until the run ends. Losing the parent can lose all pending measurements
and leave a container behind. Baseline Docker has no independent reaper, explicit resource ceilings
or manager-enforced command deadline. Use the provided bounded workloads.

## Verify

```sh
uv run ruff check .
uv run pytest -W error::ResourceWarning -v
AMPOULE_DOCKER=1 AMPOULE_SOLEN=1 uv run pytest -W error::ResourceWarning -v
```

The last command requires both cached images. The default CI runs lint and non-integration tests.

## Research

[Development plan](docs/pdp.md) · [Cycle 1 design](docs/cycles/01-research-and-design.md) ·
[Cycle 2 measurements](docs/cycles/02-docker-baseline.md) · [Evidence](docs/evidences/) ·
[Architect porting guide](docs/porting-from-architect.md) · [Conventions](AGENTS.md)
