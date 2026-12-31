"""Report only the current Linux process's security fields. Missing values stay unknown."""
import json
import os
import socket
from pathlib import Path


def parse_status(status: str) -> dict:
    """Preserve unknown fields as None rather than assuming a zero value."""
    fields = ('CapEff', 'CapBnd', 'NoNewPrivs', 'Seccomp')
    values = dict.fromkeys(fields)
    for line in status.splitlines():
        key, _, value = line.partition(':')
        if key in values:
            values[key] = value.strip()
    return values


if __name__ == '__main__':
    status = parse_status(Path('/proc/self/status').read_text())
    status.update(uid=os.getuid(), gid=os.getgid(), interfaces=sorted(name for _, name in socket.if_nameindex()))
    print(json.dumps(status))
