# Testing the Java benchmark against false positives

## Introduction

> **LO2 · Software Quality** — Ampoule checked both the work performed by Gradle and the result produced by the application. Across 20 fresh Docker workspaces, all 40 compilations ran and all 40 Java executions returned the expected Solen timeline. Regression tests also show that the benchmark rejects a skipped compilation and an incorrect result even when the command exits successfully.

**Project:** Ampoule · **Experiment:** Docker baseline, 13 December 2026

## Context and the problem

Architect generates Java projects and runs them in disposable workspaces. A later comparison of Docker policies depends on knowing that both environments perform the same work. A fast result can be misleading if Gradle skips compilation or a generated application produces incorrect output.

The first Python workload offered a cheap, reproducible check of command execution and file transfer. It hashes a fixed input and writes a known digest. Its final file check cannot distinguish a faulty first write from a correct second write. It also exercises neither Gradle nor the JVM.

Ampoule retains Python as a small reference workload. The Java tests add a separate expected result and check every execution. Each workload uses its own image and baseline.

## From a product rule to a testable requirement

The [original Solen timeline builder](https://github.com/eucaliptuskoala/solen/blob/161e2c195c5e9ef6d094d2a6e023d6b7f7349119/backend/src/main/java/org/solen/business/checkin/CheckInTimelineBuilder.java) corrects a stored streak when the gap between check-ins **exceeds** a practice's threshold. A full backend build would also introduce Spring configuration and dependency resolution. The four-class adaptation retains the rule, uses fixed dates and builds offline.

Consider the reading practice with a two-day threshold. Its input records are mixed with entries from another practice and arrive out of order.

1. **1 December** — Stored streak 7, expected display 7.
   - **Potential defect** — Recalculating the initial streak from one.

2. **3 December** — Stored streak 8, expected display 8.
   - **Potential defect** — Resetting at equality instead of strictly above the threshold.

3. **6 December** — Stored streak 9, expected display 1.
   - **Potential defect** — Letting another practice's entries on 4 and 5 December hide a three-day gap.

The expected CSV specifies all five rows in descending date order. It stays outside the container. The scenario compares standard output with that file after **each** execution. A defect shared by two executions would survive a simple comparison between them. The external expected result catches that case.

## Regression testing a misleading success

A command can return exit code 0 even when Gradle skips compilation. A JAR can also exit normally after printing an incorrect timeline. Both cases would make a timing sample look valid if the test checked only the exit code.

The following parameterised pytest test gives the first build and execution valid responses. It then injects three different outcomes into the repeat. Two return exit code 0. The assertions require the engine to identify the failed phase and request cleanup exactly once.

*Historical excerpt from the December 2026 baseline, before the readability refactor.*

```python
@pytest.mark.parametrize('bad_result', [
    [(0, '> Task :compileJava UP-TO-DATE')],
    [(1, 'failed')],
    [(0, '> Task :compileJava'), (0, 'incorrect timeline')],
])
def test_bad_repeat_is_rejected_and_cleaned_up(bad_result):
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    manager.execute.side_effect = [(0, '> Task :compileJava'), (0, solen.EXPECTED)] + bad_result
    row = BenchmarkEngine(manager, observer).trial('build', 'solen-java')
    assert 'repeat' in row.errors[0]
    assert row.removed
    manager.destroy.assert_called_once_with(row.session_id)
```

The mock makes each failure reproducible. It cannot establish that the real image can compile Java or that Docker actually removes containers. Separate integration tests cover those boundaries.

## Verification strategy

1. **Workspace contract.** The Docker integration test writes and reads a file, retrieves its archive, checks the exit code of a failed command and requests removal twice. The second request checks that cleanup can be retried safely.
2. **Offline execution.** A fresh container with networking disabled builds and runs the JAR twice. This checks whether a missing local dependency would prevent execution under a restricted network policy.
3. **Report integrity.** A reporting test mixes a successful 10 ms startup, a failed 100 ms trial and a 200 ms crash trial. The expected startup median is 10 ms. The raw report must still contain the failed trial and its error.
4. **Calculation accuracy.** A separate script recomputes all nine metric groups from the raw Java records, including the interpolated 95th percentile, without importing the benchmark engine.

The expanded local suite passed **35 tests** with both Docker integration flags enabled. The default CI workflow runs Ruff and pytest with integration tests disabled. Repeating the live checks requires Docker and the prepared Java image.

## Evaluation against real builds

The validation rules matter when interpreting the 20 pairs of observations. Each repeat below includes an executed compilation task and a verified application result.

1. **Clean Gradle build and packaging**
   - First median — 2,302.57 ms.
   - Repeat median — 2,047.08 ms.
   - Faster repeats — 20/20 sessions.

2. **Start JVM and run the JAR**
   - First median — 51.21 ms.
   - Repeat median — 50.97 ms.
   - Faster repeats — 11/20 sessions.

Across the 20 paired observations, the median saving was **252.65 ms for the build** and **0.29 ms for JAR execution**. Timing the whole process as one operation would hide where the difference occurred. The comparison also shows why the compiler check matters. The repeat was faster even though compilation ran again.

Each pair shares a workspace and always runs in the same order. Gradle's local files and host caches can persist between invocations. The evidence supports separating first and repeated build timings. It cannot isolate the cause of the speed difference.

## Reflection and learning outcome justification

The main quality improvement was making a misleading success detectable. Three conditions now have to agree before a Java trial contributes to the latency summary. Gradle must execute the intended task, both applications must produce the expected timeline, and workspace removal must be confirmed.

This demonstrates **LO2** through measurable functional and performance criteria, negative tests and repeatable validation. One remaining weakness is that the compiler check depends on Gradle’s plain-text task output. A Gradle upgrade should trigger a review of that check against both a real compilation and a skipped task.

The next comparison should run the same fixture and image under both Docker policies. A separate source-edit experiment would be needed to represent an agent fixing a compilation error. The current clean rebuilds do not establish incremental build performance or compatibility with the complete Spring Boot backend.
