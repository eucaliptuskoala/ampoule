"""Docker coordinator for the crash scenario and legacy CLI entry point."""
import subprocess
import sys
from selectors import DefaultSelector, EVENT_READ

from sandbox.docker_manager import DockerManager

IMAGE = 'python:3.12-slim'


def coordinate(image, sid):
    manager = DockerManager(image)
    try:
        if manager.execute(sid, 'pwd') != (0, '/app\n'):
            raise RuntimeError('Workspace unavailable')
        print('ready', flush=True)
        sys.stdin.read()
    finally:
        try:
            manager.destroy(sid)
        finally:
            manager.close()


def interrupt_coordinator(image, sid, timeout=15):
    command = [sys.executable, '-m', 'benchmarks.baseline', '--coordinator', image, sid]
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


if __name__ == '__main__':
    if sys.argv[1:2] == ['--coordinator']:
        coordinate(*sys.argv[2:])
    else:
        from benchmarks.cli import main
        sys.exit(main(['run', *sys.argv[1:]]))
