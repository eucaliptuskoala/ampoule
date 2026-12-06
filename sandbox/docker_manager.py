import logging
from typing import Optional
import docker
from docker.errors import DockerException, NotFound

from sandbox.manager import SandboxManager
from utils.archive import build_single_file_tar, extract_archive_member, normalize_sandbox_path

logger = logging.getLogger(__name__)


class DockerManager(SandboxManager):
    """Isolated Docker container sandbox delegating tar serialization to utils.archive."""

    def __init__(self, image: str) -> None:
        if not image or not image.strip():
            raise ValueError('DockerManager requires an explicit container image.')

        self.image = image
        client = None
        try:
            client = docker.from_env()
            client.ping()
            self.client = client
        except DockerException as exc:
            if client is not None:
                client.close()
            self.client = None
            self.init_error = str(exc)
        else:
            self.init_error = None

    def is_available(self) -> bool:
        return self.client is not None

    def _ensure_client(self) -> None:
        if not self.is_available():
            raise RuntimeError(
                f'Docker daemon is unavailable ({self.init_error}). '
                'Please ensure the Docker daemon is running.'
            )

    def _remove_container_with_retry(self, container, max_attempts: int = 2) -> None:
        for attempt in range(max_attempts):
            try:
                container.remove(force=True)
                return
            except NotFound:
                return
            except Exception as exc:
                if attempt == max_attempts - 1:
                    logger.error(
                        'Failed to clean up half-initialized container %s after %d attempts: %s',
                        container.id,
                        max_attempts,
                        exc,
                        exc_info=True,
                    )
                else:
                    logger.warning(
                        'Transient error removing half-initialized container %s (attempt %d/%d); retrying: %s',
                        container.id,
                        attempt + 1,
                        max_attempts,
                        exc,
                    )

    def create_session(self) -> str:
        self._ensure_client()
        container = self.client.containers.run(
            image=self.image,
            command='tail -f /dev/null',
            working_dir='/app',
            detach=True,
            tty=True,
        )
        try:
            exit_code, output = container.exec_run('mkdir -p /app')
            if exit_code != 0:
                detail = output.decode('utf-8', errors='replace') if output else ''
                raise RuntimeError(f'Failed to initialize /app in container (exit code {exit_code}): {detail}')
        except Exception:
            self._remove_container_with_retry(container)
            raise

        return container.id

    def execute(self, session_id: str, cmd: str) -> tuple[int, str]:
        self._ensure_client()
        container = self.client.containers.get(session_id)
        exit_code, output = container.exec_run(cmd, workdir='/app')
        output_str = output.decode('utf-8', errors='replace') if output else ''
        return (exit_code, output_str)

    def write_file(self, session_id: str, path: str, content: str) -> None:
        self._ensure_client()
        container = self.client.containers.get(session_id)

        rel_path = normalize_sandbox_path(path)
        tar_stream = build_single_file_tar(rel_path, content)
        container.put_archive('/app', tar_stream)

    def read_file(self, session_id: str, path: str) -> Optional[str]:
        self._ensure_client()
        container = self.client.containers.get(session_id)
        exit_code, output = container.exec_run(f'cat {path}', workdir='/app')
        if exit_code != 0:
            return None
        return output.decode('utf-8', errors='replace')

    def get_archive(self, session_id: str, path: str = '/tmp/project.tar.gz') -> bytes:
        self._ensure_client()
        container = self.client.containers.get(session_id)
        bits, _ = container.get_archive(path)
        return extract_archive_member(bits, path)

    def destroy(self, session_id: str) -> None:
        if not self.is_available():
            return
        try:
            container = self.client.containers.get(session_id)
            container.remove(force=True)
        except NotFound:
            return

    def close(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None
