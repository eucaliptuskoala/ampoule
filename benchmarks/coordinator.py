"""Disposable Docker coordinator for crash and recovery trials.

The parent retains the session ID so it can observe and remove the container
even when the child dies before running its own cleanup.
"""

from pathlib import Path
import subprocess
from sandbox.reaper import Lease
import sys
from selectors import DefaultSelector, EVENT_READ

from sandbox.docker_manager import DockerManager

IMAGE = 'python:3.12-slim'


def run_child_coordinator(image: str, session_id: str, directory: str = '') -> None:
    """Signal readiness after attaching, then wait for normal EOF or abrupt termination."""
    lease = Lease(Path(directory), session_id) if directory else None
    manager = DockerManager(image)
    try:
        if manager.execute(session_id, 'pwd') != (0, '/app\n'):
            raise RuntimeError('Workspace unavailable')
        print('ready', flush=True)
        sys.stdin.read()  # SIGKILL bypasses the cleanup below.
    finally:
        try:
            manager.destroy(session_id)
        finally:
            manager.close()
            if lease:
                lease.release()


def interrupt_coordinator(image: str, session_id: str, timeout: float = 15, directory=None) -> None:
    """Bound the readiness wait and kill only the child, leaving Docker available."""
    command = [sys.executable, '-m', 'benchmarks.coordinator', '--coordinator', image, session_id]
    if directory:
        command.append(str(directory))
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            with DefaultSelector() as selector:
                selector.register(child.stdout, EVENT_READ)
                if not selector.select(timeout):
                    raise TimeoutError('Coordinator readiness timed out')
                if child.stdout.read1(6) != b'ready\n':
                    raise RuntimeError('Coordinator failed to start')
            child.kill()
            child.wait(timeout=5)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


if __name__ == '__main__' and sys.argv[1:2] == ['--coordinator']:
    run_child_coordinator(*sys.argv[2:])
