# Designing an extensible benchmarking platform for sandbox execution

## Introduction

> **LO1 · Software Engineering** — Could Ampoule move from a synthetic Python task to a Java build without rewriting how it creates, observes and removes a workspace? The same execution contract supported both workloads. Across 20 fresh Java workspaces, Gradle compiled the project 40 times and every JAR produced the expected result.

**Project:** Ampoule · **Experiment:** Docker baseline, 13 December 2026

## Context and the problem

Architect generates code, runs it in a disposable workspace and may revise it after observing the result. A developer evaluating a new sandbox policy needs to know whether a change in timing comes from the runtime, the program being built or the measurement procedure.

The existing SandboxManager already defined the operations Architect needed. The design challenge for Ampoule was to preserve that interface while adding two capabilities the application itself did not need. The benchmark had to repeat the same experiment across fresh workspaces and retain evidence when the process responsible for a workspace disappeared.

## From one script to a reusable experiment

1. **Establish a working baseline.** The first prototype combined Docker calls, timing, verification and statistics in one script. The prototype output preserved individual timings and crash observations. Adding another script for Java would have duplicated the rules for starting timers, handling failures and confirming removal.
2. **Separate the parts that change for different reasons.** The platform moved session ownership into a shared engine. Scenarios define the commands and expected results. A Docker observer reads configuration and counters. The current baseline module handles the disposable coordinator and retains the original entry point.
3. **Challenge the design with a different workload.** The Python task could check file transfer and process execution, but Architect builds Java projects. A small adaptation of Solen introduced multiple source files, a compiler, JAR packaging and an application-specific result. This made it possible to see which parts of the design actually needed to change.

## System architecture

### Following one trial

1. **Prepare the workspace.** The command line selects an image and a workload. The engine asks the manager to create a fresh session and records the returned ID. The observer uses that ID to read the container settings.
2. **Perform the work.** The engine passes the same manager, observer and trial record to the selected build function. Each function knows which files to transfer, which commands to run and what counts as a correct answer.
3. **Verify cleanup.** Even if the build fails, the engine attempts to remove the workspace. A separate lookup checks whether the ID still exists. Unconfirmed removal stops the series.
4. **Preserve the evidence.** The report generator saves the individual trial records, including errors, and calculates latency statistics from successful runs.

The workload choice is visible in this excerpt from `BenchmarkEngine.trial()`. The two build functions share the session lifecycle but can define different checks.

*Historical excerpt from the December 2026 baseline, before the readability refactor.*

```python
if scenario in ('all', 'build'):
    build = scenarios.solen_build if workload == 'solen-java' else scenarios.build
    build(self.manager, self.observer, row)
```

### Where responsibilities belong

- **Runtime operations.** Direct Docker SDK calls inside every scenario would tie each workload to a particular runtime. The Docker adapter translates workspace operations into Docker calls. Its callers can use the same file and execution methods for either language.
- **Experiment control.** The CLI constructs the manager and observer and passes them into the engine. This constructor injection lets tests simulate an unavailable observer without interrupting Docker. The engine owns final cleanup even when a scenario fails.
- **Operational observation.** A coordinator cannot report its own abrupt termination. A surviving parent retains the session ID and uses the observer before intervening. The two components still depend on the same Docker daemon. That dependency limits which failures the experiment can diagnose.
- **Data and reporting.** Trial records retain individual timings, errors and cleanup status. The report generator derives summaries from successful trials and keeps the raw records available for later inspection. JSON lets an assessor check the calculation without running a service.

## Architecture validation through Solen

The Java extension exposed a weakness in using a single execution timer. Gradle can spend seconds building an artifact that the JVM then runs in milliseconds. One combined number would make it hard to identify which operation changed.

**What changed**

- The CLI and configuration gained a workload choice. The engine selects one of two build functions.
- The Solen workload definition lists the source files, build command and JAR command. The image recipe supplies Gradle and Java 17.
- The Java scenario records separate build and execution timings and checks the output twice. Reporting collects the named timing fields so both workloads can retain meaningful phase names.

**What stayed the same**

- Both workloads use the same manager interface, Docker implementation and observer.
- Both follow the same session creation, error handling, cleanup verification and report-writing path.

**What the measurements revealed**

The Java run summary records 20 successful trials and 20 verified removals. The median within-session saving was **252.65 ms for Gradle** and **0.29 ms for JAR execution**. Separate timers located the measurable difference in the build phase. The quality evidence explains how the tests reject skipped compilation and incorrect output.

The same design also preserved a distinction important for maintenance. All 23 Python experiment containers were eventually removed, yet three remained present at the two-second observation after coordinator loss. The lifecycle evidence explains why those findings can coexist.

## Reflection and learning outcome justification

The strongest evidence for LO1 is the path from an initial working script to a design tested by a new requirement. Retaining Architect's interface limited changes to the execution layer. Introducing the Solen workload revealed where the benchmark itself needed more detail, particularly in timing and validation.

**Workload extensibility has been demonstrated. Runtime interchangeability remains a hypothesis.** The engine still branches on workload name, and the CLI, observer and crash coordinator still rely on Docker. A direct choice between two build functions keeps the current control flow easy to follow. A growing list of workloads would make this branching harder to maintain.

The next design test is to run the same contract and workload checks against a hardened Docker manager. A second Docker policy would test policy substitution. A runtime with a different lifecycle, such as Kubernetes Jobs, would be needed to evaluate how well the observation and recovery design transfers beyond Docker.
