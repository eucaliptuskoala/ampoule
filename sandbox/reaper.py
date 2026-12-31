"""Local, single-host leases. Only verified IDs in a private run directory are eligible."""
import logging
import os
import subprocess
import sys
from contextlib import contextmanager
from fcntl import LOCK_EX, LOCK_NB, flock
from pathlib import Path
from tempfile import mkdtemp
from threading import Event, Thread
from time import sleep, time

import docker
from docker.errors import NotFound

LABEL = 'ampoule.run'
HEARTBEAT = 5
EXPIRY = 30
INTERVAL = 5


class Lease:
    """Hold a host lock throughout ownership, including long builds and scheduler pauses."""

    def __init__(self, directory: Path, session_id: str):
        self.file = (directory / session_id).open('a')
        self.stop = Event()
        try:
            flock(self.file, LOCK_EX | LOCK_NB)
            os.utime(self.file.fileno())
            self.thread = Thread(target=self._renew, daemon=True)
            self.thread.start()
        except BaseException:
            self.file.close()
            raise

    def _renew(self):
        while not self.stop.wait(HEARTBEAT):
            os.utime(self.file.fileno())

    def release(self):
        self.stop.set()
        self.thread.join()
        self.file.close()


def sweep(client, directory: Path):
    """Recheck expiry under lock and require an exact ID and run label before removal."""
    for path in directory.iterdir():
        if len(path.name) != 64 or any(char not in '0123456789abcdef' for char in path.name):
            continue
        try:
            with path.open() as lease:
                try:
                    flock(lease, LOCK_EX | LOCK_NB)
                except BlockingIOError:
                    continue
                if time() - os.fstat(lease.fileno()).st_mtime < EXPIRY:
                    continue
                try:
                    container = client.containers.get(path.name)
                    if container.id != path.name or container.labels.get(LABEL) != directory.name:
                        logging.warning('Ignoring foreign session %s', path.name)
                        continue
                    container.remove(force=True)
                    logging.warning('Removed expired session %s', path.name)
                except NotFound:
                    pass
                path.unlink(missing_ok=True)
        except FileNotFoundError:
            continue
        except (docker.errors.DockerException, OSError):
            logging.exception('Retrying lease %s on next sweep', path.name)


def watch(directory: Path, parent: int):
    """Stay alive after parent loss until the last registered session is gone."""
    client = docker.from_env(timeout=5)
    try:
        while directory.exists():
            sweep(client, directory)
            if os.getppid() != parent and not any(directory.iterdir()):
                return
            sleep(INTERVAL)
    finally:
        client.close()


@contextmanager
def independent_reaper():
    """One worker per experiment. Keep outstanding leases available after an interrupted run."""
    directory = Path(mkdtemp(prefix='ampoule-'))
    worker = subprocess.Popen(
        [sys.executable, '-m', 'sandbox.reaper', str(directory), str(os.getpid())],
        start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    )
    try:
        yield directory
        if worker.poll() is not None:
            raise RuntimeError('Reaper stopped unexpectedly')
    finally:
        if not any(directory.iterdir()):
            worker.terminate()
            worker.wait()
            directory.rmdir()


if __name__ == '__main__':
    watch(Path(sys.argv[1]), int(sys.argv[2]))
