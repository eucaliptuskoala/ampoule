from docker import DockerClient
from docker.errors import NotFound

from benchmarks.models import ResourceSnapshot


class DockerObserver:
    """Read Docker state using a client owned by the caller."""

    def __init__(self, client: DockerClient):
        self.client = client

    def exists(self, session_id: str) -> bool:
        """Only a confirmed 404 means absent. Propagate observation failures."""
        try:
            self.client.containers.get(session_id)
        except NotFound:
            return False
        return True

    def inspect(self, session_id: str) -> dict:
        """Read explicit Docker settings. Process-level checks run separately."""
        config = self.client.containers.get(session_id).attrs['HostConfig']
        fields = ('Memory', 'NanoCpus', 'CpuQuota', 'PidsLimit', 'NetworkMode', 'CapDrop', 'SecurityOpt', 'Privileged')
        return {key: config[key] for key in fields}

    def sample_resources(self, session_id: str) -> ResourceSnapshot:
        """Read cumulative CPU nanoseconds and current memory bytes. Snapshots can miss peaks."""
        stats = self.client.containers.get(session_id).stats(stream=False, one_shot=True)
        return ResourceSnapshot(
            memory_bytes=stats['memory_stats']['usage'],
            cpu_ns=stats['cpu_stats']['cpu_usage']['total_usage'],
        )

    def environment_info(self) -> dict:
        """Record resources visible to the Docker daemon."""
        info = self.client.info()
        return {key: info[key] for key in ('ServerVersion', 'Architecture', 'NCPU', 'MemTotal', 'OperatingSystem')}

    def resources(self, session_id: str) -> dict:
        """Read cgroup v2 lifetime counters after the timed work, including the probe itself."""
        container = self.client.containers.get(session_id)
        files = ('memory.peak', 'memory.max', 'memory.events', 'cpu.max', 'cpu.stat',
                 'pids.max', 'pids.current', 'pids.peak', 'pids.events')
        # One exec avoids one Docker round trip per counter.
        script = 'for f do echo "@$f"; cat "/sys/fs/cgroup/$f" 2>/dev/null || :; done'
        code, output = container.exec_run(['sh', '-c', script, 'probe', *files])
        if code:
            raise RuntimeError('Cannot inspect cgroup counters')
        counters = {}
        for section in output.decode().split('@')[1:]:
            key, _, raw = section.strip().partition('\n')
            if not raw:
                counters[key] = None
            elif key.endswith(('.events', '.stat')):
                counters[key] = {name: int(value) for name, value in
                                 (line.split() for line in raw.splitlines())}
            else:
                counters[key] = int(raw) if raw.isdecimal() else raw
        return counters


# Linux UAPI capability numbers, in bit order. Preserve unknown future bits.
CAPABILITIES = """CHOWN DAC_OVERRIDE DAC_READ_SEARCH FOWNER FSETID KILL SETGID SETUID SETPCAP
LINUX_IMMUTABLE NET_BIND_SERVICE NET_BROADCAST NET_ADMIN NET_RAW IPC_LOCK IPC_OWNER SYS_MODULE
SYS_RAWIO SYS_CHROOT SYS_PTRACE SYS_PACCT SYS_ADMIN SYS_BOOT SYS_NICE SYS_RESOURCE SYS_TIME
SYS_TTY_CONFIG MKNOD LEASE AUDIT_WRITE AUDIT_CONTROL SETFCAP MAC_OVERRIDE MAC_ADMIN SYSLOG
WAKE_ALARM BLOCK_SUSPEND AUDIT_READ PERFMON BPF CHECKPOINT_RESTORE""".split()


def decode_capabilities(mask: str | None) -> dict | None:
    """Decode the observed bits without treating missing data as zero privileges."""
    if mask is None:
        return None
    bits = int(mask, 16)
    names = []
    for index in range(bits.bit_length()):
        if bits & (1 << index):
            names.append('CAP_' + CAPABILITIES[index] if index < len(CAPABILITIES) else f'UNKNOWN_{index}')
    return dict(mask=mask, count=len(names), names=names)
