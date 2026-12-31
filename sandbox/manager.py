from abc import ABC, abstractmethod
from typing import Optional


class SandboxManager(ABC):
    """Runtime contract shared by benchmark scenarios and the optional code generation agent."""

    @abstractmethod
    def create_session(self) -> str:
        """Create a new sandbox session and return its session identifier."""
        ...

    @abstractmethod
    def execute(self, session_id: str, cmd: str) -> tuple[int, str]:
        """Execute a command in the sandbox session, returning (exit_code, output)."""
        ...

    @abstractmethod
    def write_file(self, session_id: str, path: str, content: str) -> None:
        """Write a text file at the given relative or absolute path in the sandbox."""
        ...

    @abstractmethod
    def read_file(self, session_id: str, path: str) -> Optional[str]:
        """Read a text file from the sandbox."""
        ...

    @abstractmethod
    def get_archive(self, session_id: str, path: str) -> bytes:
        """Extract a file or directory as tar bytes from the sandbox."""
        ...

    @abstractmethod
    def destroy(self, session_id: str) -> None:
        """Destroy and cleanup the sandbox session."""
        ...

    def close(self) -> None:
        """Release any underlying client resources held by the manager."""
        return None
