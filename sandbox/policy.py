"""Resource budgets for the local Docker experiment."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class HardeningPolicy:
    memory_mib: int = 1024
    cpus: float = 2
    pids: int = 64
    deadline_seconds: float = 60

    def __post_init__(self):
        for value in (self.memory_mib, self.cpus, self.pids, self.deadline_seconds):
            if not isfinite(value) or value <= 0:
                raise ValueError('Resource budgets must be finite and positive')

    def docker_options(self) -> dict:
        """Keep the workspace writable for the unprivileged build user."""
        memory = self.memory_mib * 1024**2
        return dict(
            mem_limit=memory, memswap_limit=memory,
            nano_cpus=int(self.cpus * 10**9), pids_limit=self.pids,
            user='1000:1000', privileged=False, cap_drop=['ALL'],
            security_opt=['no-new-privileges'], network_mode='none',
            environment={'HOME': '/app'},
        )
