import json
import re
from typing import Any, Optional


def extract_text(response: Any) -> str:
    """Extract string content from LangChain AIMessage or raw response, supporting list parts."""
    if hasattr(response, 'content'):
        content = response.content
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and 'text' in item:
                    parts.append(str(item['text']))
                elif hasattr(item, 'text'):
                    parts.append(str(getattr(item, 'text')))
                else:
                    parts.append(str(item))
            return '\n'.join(parts)
        return str(content)
    return str(response)


def extract_json_block(text: str) -> Optional[str]:
    # 1. Prefer fenced ```json ... ``` blocks, then any ``` ... ``` block
    match = re.search(r'```json\s*([\s\S]*?)\s*```', text, re.IGNORECASE)
    if not match:
        match = re.search(r'```\s*([\s\S]*?)\s*```', text)
    if match:
        return match.group(1).strip()

    # 2. Scan for the earliest balanced JSON array or object without breaking on inner brackets
    decoder = json.JSONDecoder(strict=False)
    for idx, ch in enumerate(text):
        if ch not in ('[', '{'):
            continue
        try:
            _, end_idx = decoder.raw_decode(text, idx)
            return text[idx:end_idx].strip()
        except json.JSONDecodeError:
            continue

    return None


def parse_response(response: Any) -> list[dict[str, str]]:
    """Parse an LLM response into a list of file dictionaries with 'path' and 'content' keys."""
    raw_text = extract_text(response)
    json_str = extract_json_block(raw_text) or raw_text.strip()

    try:
        data = json.loads(json_str, strict=False)
    except json.JSONDecodeError as err:
        raise ValueError(f'Failed to parse LLM response as JSON: {err}\nResponse was:\n{raw_text[:300]}')

    if isinstance(data, dict):
        if 'files' in data and isinstance(data['files'], list):
            data = data['files']
        elif 'path' in data and 'content' in data:
            data = [data]
        else:
            raise ValueError(f'Expected a list of files or object with "files", got keys: {list(data.keys())}')

    if not isinstance(data, list):
        raise ValueError(f'Expected a JSON array of files, got {type(data).__name__}')

    files: list[dict[str, str]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        path = item.get('path')
        content = item.get('content')

        if path and content is not None:
            files.append({
                'path': str(path).strip(),
                'content': str(content),
            })

    return files
