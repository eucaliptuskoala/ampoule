"""Static inputs and per-session checks. Session ownership stays with the engine."""
import json
from pathlib import Path
from time import perf_counter

from workloads import solen
from workloads.delays import DELAYS

WORKLOADS = Path(__file__).parents[1] / 'workloads'
BUILD = (WORKLOADS / 'build.py').read_text()
ISOLATION = (WORKLOADS / 'isolation.py').read_text()
EXPECTED_SHA256 = '0c77bc0a0795a93612d45256897456d0fcb24f151c44c150d07ecd03f4ef5168'


def timed(row, key, operation, *args):
    start = perf_counter()
    try:
        return operation(*args)
    finally:
        row.measurements[key] = round((perf_counter() - start) * 1000, 3)


def build(manager, observer, row):
    sid = row.session_id
    manager.write_file(sid, 'build.py', BUILD)
    row.idle = observer.sample_resources(sid)
    for phase in ('first_ms', 'warm_ms'):
        result = timed(row, phase, manager.execute, sid, 'python build.py')
        if result != (0, 'built\n'):
            raise RuntimeError(f'{phase} returned {result!r}')
    row.after = observer.sample_resources(sid)
    if manager.read_file(sid, 'result.txt') != EXPECTED_SHA256:
        raise RuntimeError('Unexpected build checksum')


def isolation(manager, row):
    manager.write_file(row.session_id, 'isolation.py', ISOLATION)
    code, output = manager.execute(row.session_id, 'python isolation.py')
    if code:
        raise RuntimeError(output)
    row.isolation = json.loads(output)


def delay(manager, row):
    for name, cmd in DELAYS:
        code, _ = timed(row, name + '_ms', manager.execute, row.session_id, cmd)
        row.measurements[name + '_exit'] = code
        if code != {'guard': 124, 'delay': 0}[name]:
            raise RuntimeError(f'{name} returned {code}')


def solen_build(manager, observer, row):
    sid = row.session_id
    for name in solen.SOURCES:
        manager.write_file(sid, name, (solen.PROJECT / name).read_text())

    row.idle = observer.sample_resources(sid)
    for phase in ('first', 'repeat'):
        code, output = timed(row, f'{phase}_gradle_ms', manager.execute, sid, solen.BUILD)
        if code or '> Task :compileJava' not in output.splitlines():
            raise RuntimeError(f'{phase} compilation failed or skipped: {output[-1000:]}')

        code, output = timed(row, f'{phase}_jar_ms', manager.execute, sid, solen.RUN)
        if code or output != solen.EXPECTED:
            raise RuntimeError(f'{phase} timeline mismatch (exit {code}): {output[:500]}')
    row.after = observer.sample_resources(sid)
