from typing import Any, Optional, TypedDict


class CodegenState(TypedDict):
    session_id: str
    diagram: Any
    stems: dict[int, list[str]]
    stem_order: list[int]
    completed_stems: list[int]
    current_stem_index: int
    generated_files: dict[str, str]
    build_retry_count: int
    build_errors: list[str]
    archive_bytes: Optional[bytes]
    is_success: bool
