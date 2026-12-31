import io
import re
import tarfile
from typing import Iterable


def _sanitize_slug(
    value: str,
    *,
    allowed_pattern: str,
    default: str,
    max_length: int,
) -> str:
    """Restrict names to a single bounded component and fall back for empty results."""
    cleaned = re.sub(allowed_pattern, '-', value)
    cleaned = re.sub(r'\.{2,}', '-', cleaned)
    cleaned = re.sub(r'-{2,}', '-', cleaned).strip('.-_')
    truncated = cleaned[:max_length].rstrip('.-_')
    if not truncated or truncated in {'.', '..'}:
        return default
    return truncated


def sanitize_archive_stem(project_name: str, default: str = 'project', max_length: int = 80) -> str:
    """Sanitize a project name into a single safe filename stem for generated archives."""
    return _sanitize_slug(
        project_name,
        allowed_pattern=r'[^A-Za-z0-9._-]+',
        default=default,
        max_length=max_length,
    )


def sanitize_gradle_name(project_name: str, default: str = 'project', max_length: int = 80) -> str:
    """Sanitize a project name into a lowercase Groovy-safe Gradle rootProject.name."""
    return _sanitize_slug(
        project_name.lower(),
        allowed_pattern=r'[^a-z0-9_-]+',
        default=default,
        max_length=max_length,
    )


def normalize_sandbox_path(path: str) -> str:
    """Normalize container file paths relative to /app."""
    rel_path = path.lstrip('/')
    if rel_path.startswith('app/'):
        rel_path = rel_path[4:]
    return rel_path


def build_single_file_tar(rel_path: str, content: str) -> io.BytesIO:
    """Serialize a UTF-8 file payload into an in-memory tar stream for container upload."""
    tar_stream = io.BytesIO()
    data = content.encode('utf-8')

    with tarfile.open(fileobj=tar_stream, mode='w') as tar:
        info = tarfile.TarInfo(name=rel_path)
        info.size = len(data)
        info.mode = 0o644
        tar.addfile(info, io.BytesIO(data))

    tar_stream.seek(0)
    return tar_stream


def extract_archive_member(chunks: Iterable[bytes], path: str) -> bytes:
    """Assemble Docker stream chunks and unpack the embedded .tar.gz file when applicable."""
    out = io.BytesIO()
    for chunk in chunks:
        out.write(chunk)
    out.seek(0)

    if path.endswith('.tar.gz'):
        with tarfile.open(fileobj=out, mode='r') as outer_tar:
            for member in outer_tar.getmembers():
                extracted_file = outer_tar.extractfile(member)
                if extracted_file:
                    return extracted_file.read()

    return out.getvalue()
