# Who removes a sandbox when its coordinator disappears?

## Introduction

> **LO3 · Software Maintenance** — The Docker baseline exposed a gap in Architect's cleanup process. All 20 ordinary sessions disappeared after explicit removal. All three interrupted sessions were still present two seconds after coordinator loss. The benchmark parent subsequently removed them and verified the absence of all 23 session IDs.

**Project:** Ampoule · **Environment:** Docker Desktop 29.10.1, ARM64 · **Date:** 13 December 2026

## Context and the problem

Architect's Python service creates a disposable workspace for generated code. It may need several commands to compile a project, inspect an error and retry. The Docker adapter therefore keeps the container available between commands. This also creates an operational dependency. The application must eventually ask Docker to remove that workspace.

The porting review identified a failure path. The Python process can terminate before reaching its cleanup block while the Docker service continues to run. A normal integration test that always calls `destroy()` cannot reveal what Docker retains when that call never arrives.

## Design decision and operational ownership

One option was to log whether the manager returned from `destroy()`. That signal disappears with the process whose failure matters most. Ampoule instead keeps the session ID in a surviving parent process. A Docker observer can query the ID even after the coordinator is gone. The parent can therefore record the outcome even if the child never reaches its cleanup block.

The observer distinguishes three results. Docker can return the container, explicitly report the ID as missing, or fail to answer. Only a confirmed missing ID supports successful removal. A connection error leaves the outcome unknown. Both the manager and observer depend on the same Docker service, so this design cannot independently diagnose a daemon outage.

The observer handles only Docker's explicit `NotFound` response as absence. Other errors reach the engine, which records an unknown cleanup outcome and halts the series.

```python
def exists(self, session_id: str) -> bool:
    """Only a confirmed 404 means absent. Propagate observation failures."""
    try:
        self.client.containers.get(session_id)
    except NotFound:
        return False
    return True
```

## Verification in a running environment

The engine creates a fresh session for every trial. The order of observation and intervention is the key difference between the two paths.

1. **Preparation**
   - **Ordinary session** — Upload and execute the Python workload.
   - **Coordinator loss** — Parent retains the ID. A disposable coordinator verifies the workspace and signals readiness.

2. **Event**
   - **Ordinary session** — Manager requests removal.
   - **Coordinator loss** — Parent terminates the child while it is idle. Docker remains available.

3. **First observation**
   - **Ordinary session** — Look up the ID after removal.
   - **Coordinator loss** — Wait two seconds and look up the ID before any fallback removal.

4. **Finding**
   - **Ordinary session** — 20 of 20 IDs absent.
   - **Coordinator loss** — 3 of 3 IDs present.

5. **Final safeguard**
   - **Ordinary session** — Confirm cleanup.
   - **Coordinator loss** — Parent requests removal and verifies each ID again.

The coordinator implementation bounds the readiness wait. Keeping creation in the parent makes cleanup possible if the child never becomes ready. The trade-off is a narrower experiment. It covers loss after attachment, leaving failures during creation and active compilation open.

### Reading a crash record

The first 20 entries in the raw trial records cover ordinary sessions. The final three contain the following fields.

```json
{
  "scenario": "crash",
  "orphan_at_2s": true,
  "removed": true,
  "errors": []
}
```

The two booleans describe different moments. The container existed at the observation point. The parent then removed it. A dashboard showing only **23/23 successful trials** would conceal the operational finding. The report generator therefore exposes the orphan count, unknown observations and final removal count separately.

## Maintenance safeguards and handover

A benchmark can create its own maintenance problem if failed trials keep allocating workspaces. The engine attempts cleanup in a finalisation block and stops starting new sessions when removal cannot be confirmed. Engine tests exercise a readiness timeout, unavailable metrics, uncertain cleanup and the ordering of the crash observation. Observer tests check that a Docker connection error cannot pass as a missing container.

For a maintainer reviewing a run:

1. Check `cleanup_unknown` and `verified_removed` in the summary. If any removal is uncertain, consult the session ID and errors in the raw record before another run.
2. Check `orphans_at_2s` and `unknown_at_2s` separately. A failed observation provides no evidence of automatic recovery.
3. Compare the crash records with the summary. Count only known observations when calculating the orphan rate. Keep unknown observations visible so that missing data cannot make recovery appear more reliable.

## Evaluation and learning outcome justification

The operational improvement delivered here is a repeatable way to detect abandoned workspaces, contain failures in the benchmark itself and preserve diagnostic evidence for a maintainer. This supports **LO3** through observation of a running system, automated lifecycle checks and an infrastructure recommendation grounded in observed behaviour.

Three trials demonstrate that the failure can recur. They do not estimate how often it happens in production. Docker's ID lookup also includes stopped containers, so these results cannot quantify continued CPU or memory consumption. The parent intervened after two seconds, leaving later automatic recovery unmeasured.

**Recommendation for Architect.** Evaluate a cleanup process that can survive coordinator loss. Retain the two-second observation for comparison, then check whether an abandoned test session disappears within the proposed 60-second window while an active control session survives. Record both outcomes before fallback cleanup. The 60-second window is a proposed engineering target. Automatic recovery remains unimplemented in this baseline.
