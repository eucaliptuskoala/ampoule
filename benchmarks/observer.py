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
        config = self.client.containers.get(session_id).attrs['HostConfig']
        fields = ('Memory', 'NanoCpus', 'CpuQuota', 'PidsLimit', 'NetworkMode', 'CapDrop', 'SecurityOpt', 'Privileged')
        return {key: config[key] for key in fields}

    def sample_resources(self, session_id: str) -> ResourceSnapshot:
        stats = self.client.containers.get(session_id).stats(stream=False, one_shot=True)
        return ResourceSnapshot(
            memory_bytes=stats['memory_stats']['usage'],
            cpu_ns=stats['cpu_stats']['cpu_usage']['total_usage'],
        )

    def environment_info(self) -> dict:
        info = self.client.info()
        return {key: info[key] for key in ('ServerVersion', 'Architecture', 'NCPU', 'MemTotal', 'OperatingSystem')}
