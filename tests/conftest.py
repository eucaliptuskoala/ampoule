import io
import tarfile
import uuid
from typing import Iterator, Optional

import pytest

from sandbox.manager import SandboxManager
from utils.archive import normalize_sandbox_path


class MockSandboxManager(SandboxManager):
    """In-memory SandboxManager double for deterministic contract tests."""

    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, str]] = {}

    def create_session(self) -> str:
        session_id = f'mock-{uuid.uuid4().hex[:8]}'
        self.sessions[session_id] = {}
        return session_id

    def execute(self, session_id: str, cmd: str) -> tuple[int, str]:
        if session_id not in self.sessions:
            raise KeyError(f'Unknown sandbox session: {session_id}')

        return (0, f'executed: {cmd}')

    def write_file(self, session_id: str, path: str, content: str) -> None:
        if session_id not in self.sessions:
            raise KeyError(f'Unknown sandbox session: {session_id}')

        rel_path = normalize_sandbox_path(path)
        self.sessions[session_id][rel_path] = content

    def read_file(self, session_id: str, path: str) -> Optional[str]:
        if session_id not in self.sessions:
            raise KeyError(f'Unknown sandbox session: {session_id}')

        rel_path = normalize_sandbox_path(path)
        return self.sessions[session_id].get(rel_path)

    def get_archive(self, session_id: str, path: str = '/tmp/project.tar.gz') -> bytes:
        if session_id not in self.sessions:
            raise KeyError(f'Unknown sandbox session: {session_id}')

        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz') as tar:
            for file_path, content in self.sessions[session_id].items():
                data = content.encode('utf-8')
                info = tarfile.TarInfo(name=file_path)
                info.size = len(data)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))

        return buf.getvalue()

    def destroy(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)

    def close(self) -> None:
        self.sessions.clear()


@pytest.fixture
def mock_sandbox() -> Iterator[MockSandboxManager]:
    sb = MockSandboxManager()
    try:
        yield sb
    finally:
        sb.close()
