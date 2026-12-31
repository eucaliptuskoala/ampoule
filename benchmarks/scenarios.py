"""Static inputs and per-session checks. Session ownership stays with the engine."""

import json
from pathlib import Path
from time import perf_counter

from benchmarks.models import TrialResult
from benchmarks.observer import decode_capabilities
from sandbox.manager import SandboxManager
from sandbox.hardened_docker import CommandTimeout, HardenedDockerManager
from workloads import solen
from workloads.delays import DELAYS

WORKLOADS = Path(__file__).parents[1] / 'workloads'
BUILD = (WORKLOADS / 'build.py').read_text()
ISOLATION = (WORKLOADS / 'isolation.py').read_text()
EXPECTED_SHA256 = '0c77bc0a0795a93612d45256897456d0fcb24f151c44c150d07ecd03f4ef5168'


def measure_duration(trial_result: TrialResult, key: str, operation, *args):
    """Record caller elapsed milliseconds even if the operation raises."""
    start = perf_counter()
    try:
        return operation(*args)
    finally:
        trial_result.measurements[key] = round((perf_counter() - start) * 1000, 3)


def run_python_build(manager: SandboxManager, observer, trial_result: TrialResult) -> None:
    """Run twice in one workspace. Only the final result file is checked."""
    session_id = trial_result.session_id
    manager.write_file(session_id, 'build.py', BUILD)
    trial_result.idle = observer.sample_resources(session_id)

    # Preserve the original Python report keys for the first and repeat phases.
    for phase, metric in (('first', 'first_ms'), ('repeat', 'warm_ms')):
        result = measure_duration(trial_result, metric, manager.execute, session_id, 'python build.py')
        if result != (0, 'built\n'):
            raise RuntimeError(f'{phase} returned {result!r}')
    trial_result.after = observer.sample_resources(session_id)
    if manager.read_file(session_id, 'result.txt') != EXPECTED_SHA256:
        raise RuntimeError('Unexpected build checksum')


def inspect_process_isolation(manager: SandboxManager, trial_result: TrialResult) -> None:
    """Read effective process restrictions inside the sandbox."""
    manager.write_file(trial_result.session_id, 'isolation.py', ISOLATION)
    code, output = manager.execute(trial_result.session_id, 'python isolation.py')
    if code:
        raise RuntimeError(output)
    status = json.loads(output)
    status['capabilities'] = {
        'effective': decode_capabilities(status['CapEff']),
        'bounding': decode_capabilities(status['CapBnd']),
    }
    trial_result.isolation = status


def run_delay_controls(manager: SandboxManager, trial_result: TrialResult) -> None:
    """Expect normal completion (0) and GNU timeout (124). The manager sets no deadline."""
    for name, cmd in DELAYS:
        code, _ = measure_duration(trial_result, name + '_ms', manager.execute, trial_result.session_id, cmd)
        trial_result.measurements[name + '_exit'] = code
        if code != {'guard': 124, 'delay': 0}[name]:
            raise RuntimeError(f'{name} returned {code}')


def run_solen_build(manager: SandboxManager, observer, trial_result: TrialResult) -> None:
    """Time each clean build and JAR separately. Resource counters cover both pairs."""
    session_id = trial_result.session_id
    for name in solen.SOURCES:
        manager.write_file(session_id, name, (solen.PROJECT / name).read_text())

    trial_result.idle = observer.sample_resources(session_id)
    for phase in ('first', 'repeat'):
        code, output = measure_duration(trial_result, f'{phase}_gradle_ms', manager.execute, session_id, solen.BUILD)
        # Exact matching rejects skipped compilation such as UP-TO-DATE.
        if code or '> Task :compileJava' not in output.splitlines():
            raise RuntimeError(f'{phase} compilation failed or skipped: {output[-1000:]}')

        code, output = measure_duration(trial_result, f'{phase}_jar_ms', manager.execute, session_id, solen.RUN)
        # The reference CSV stays on the host. Check both invocations independently.
        if code or output != solen.EXPECTED:
            raise RuntimeError(f'{phase} timeline mismatch (exit {code}): {output[:500]}')
    trial_result.after = observer.sample_resources(session_id)


def check_deadline(manager, trial: TrialResult):
    """Compare the same plain sleep with a short manager deadline in a disposable session."""

    if isinstance(manager, HardenedDockerManager):
        try:
            measure_duration(trial, 'deadline_ms', manager.execute_with_deadline, trial.session_id, 'sleep 0.3', 0.1)
        except CommandTimeout:
            trial.deadline_exceeded = True
            return
        trial.deadline_exceeded = False
        raise RuntimeError('Delay completed despite deadline')

    code, _ = measure_duration(trial, 'deadline_ms', manager.execute, trial.session_id, 'sleep 0.3')
    trial.deadline_exceeded = False
    if code:
        raise RuntimeError('Baseline delay failed')


def check_containment(manager, observer, trial: TrialResult):
    """Record both profiles. Require effective cgroup limits before applying bounded demand."""

    inspect_process_isolation(manager, trial)
    session_id = trial.session_id
    limits = observer.resources(session_id)
    trial.containment = {'before': limits}
    if not isinstance(manager, HardenedDockerManager):
        return

    policy = manager.policy
    status = trial.isolation
    quota, period = (limits.get('cpu.max') or 'max 1').split()
    checks = {
        'memory': limits.get('memory.max') == policy.memory_mib * 1024**2,
        'cpu': quota != 'max' and int(quota) / int(period) == policy.cpus,
        'pids': limits.get('pids.max') == policy.pids,
        'network': status['interfaces'] == ['lo'] and trial.settings['NetworkMode'] == 'none',
        'non_root': status['uid'] != 0 and status['gid'] != 0,
        'privileges': status['NoNewPrivs'] == '1' and not trial.settings['Privileged'],
        'seccomp': status['Seccomp'] == '2',
        'capabilities': all(status[key] == '0000000000000000' for key in ('CapEff', 'CapBnd')),
    }
    trial.containment['checks'] = checks
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f'Containment checks failed: {failed}')

    manager.write_file(session_id, 'resources.py', (WORKLOADS / 'resources.py').read_text())
    code, output = manager.execute(session_id, 'python resources.py')
    if code:
        raise RuntimeError(output[-500:])
    demand = json.loads(output)
    trial.containment['demand'] = demand
    if any(demand['exit_codes']):
        raise RuntimeError('Bounded worker failed')
