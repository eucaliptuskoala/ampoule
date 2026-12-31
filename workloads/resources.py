"""Finite CPU, memory and task demand with no external traffic."""
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic


def counters():
    root = Path('/sys/fs/cgroup')
    return {
        'cpu': dict(line.split() for line in (root / 'cpu.stat').read_text().splitlines()),
        'memory': int((root / 'memory.current').read_text()),
        'tasks': int((root / 'pids.current').read_text()),
    }


if __name__ == '__main__':
    before = counters()
    data = bytearray(8 * 1024 * 1024)
    workers = []
    try:
        for _ in range(3):
            workers.append(subprocess.Popen([sys.executable, '-c',
                'from time import monotonic\nend = monotonic()+0.5\nwhile monotonic()<end: pass']))
        during = counters()
        end = monotonic() + 0.5
        while monotonic() < end:
            pass
    finally:
        for worker in workers:
            worker.wait()
    print(json.dumps(dict(before=before, during=during, after=counters(),
                          exit_codes=[worker.returncode for worker in workers])))
