"""Restricted Docker sessions with a host-side command deadline."""
from concurrent.futures import Future
from pathlib import Path
from threading import Thread

from docker.errors import NotFound

from sandbox.docker_manager import DockerManager
from sandbox.policy import HardeningPolicy
from sandbox.reaper import LABEL, Lease


class CommandTimeout(TimeoutError):
    """The manager exceeded its budget and confirmed removal of the workspace."""


class HardenedDockerManager(DockerManager):
    def __init__(self, image: str, policy=HardeningPolicy(), directory: Path | None = None):
        super().__init__(image)
        self.policy = policy
        self.directory = directory
        self.leases = {}
        self.registered = set()

    def _container_options(self):
        options = self.policy.docker_options()
        if self.directory:
            options['labels'] = {LABEL: self.directory.name}
        return options

    def _prepare_workspace(self, container):
        # Docker creates /app as root. Only this fixed setup command runs as its owner.
        return container.exec_run(['chmod', '1777', '/app'], user='0:0')

    def create_session(self):
        session_id = super().create_session()
        try:
            if self.directory:
                self.leases[session_id] = Lease(self.directory, session_id)
                self.registered.add(session_id)
        except BaseException:
            super().destroy(session_id)
            raise
        return session_id

    def release(self, session_id):
        """Stop renewing before the disposable child takes ownership."""
        lease = self.leases.pop(session_id, None)
        if lease:
            lease.release()

    def destroy(self, session_id):
        try:
            super().destroy(session_id)
            if self.directory and session_id in self.registered:
                (self.directory / session_id).unlink(missing_ok=True)
                self.registered.remove(session_id)
        finally:
            self.release(session_id)

    def execute(self, session_id: str, cmd: str) -> tuple[int, str]:
        """A deadline invalidates the entire session, including any descendant processes."""
        return self.execute_with_deadline(session_id, cmd, self.policy.deadline_seconds)

    def execute_with_deadline(self, session_id, cmd, seconds):
        result = Future()

        def execute():
            try:
                result.set_result(DockerManager.execute(self, session_id, cmd))
            except Exception as error:
                result.set_exception(error)

        worker = Thread(target=execute, daemon=True)
        worker.start()
        worker.join(seconds)
        if result.done():
            return result.result()

        self.destroy(session_id)
        worker.join(1)
        try:
            self.client.containers.get(session_id)
        except NotFound:
            raise CommandTimeout(f'Session removed after {seconds}s command deadline') from None
        raise RuntimeError('Deadline exceeded but removal is unconfirmed')

    def close(self):
        for session_id in list(self.leases):
            self.release(session_id)
        super().close()
