"""Report only the current Linux process's security fields. Missing values stay unknown."""
import json
from pathlib import Path


def parse_status(status: str) -> dict:
    fields = ('CapEff', 'CapBnd', 'NoNewPrivs', 'Seccomp')
    values = dict.fromkeys(fields)
    for line in status.splitlines():
        key, _, value = line.partition(':')
        if key in values:
            values[key] = value.strip()
    return values


if __name__ == '__main__':
    print(json.dumps(parse_status(Path('/proc/self/status').read_text())))
