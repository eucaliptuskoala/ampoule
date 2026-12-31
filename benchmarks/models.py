from dataclasses import asdict, dataclass, field
from sandbox.policy import HardeningPolicy


@dataclass(frozen=True)
class BenchmarkConfig:
    """Resolve optional counts once, before Docker is contacted."""

    image: str
    runtime: str = 'docker'
    iterations: int | None = None
    crash_iterations: int | None = None
    scenario: str = 'all'
    workload: str = 'python'
    policy: dict | None = None

    def __post_init__(self):
        """Normalize the crash-only alias to zero regular trials and one crash count."""
        if self.runtime not in ('docker', 'hardened'):
            raise ValueError('Unknown runtime')
        if self.runtime == 'hardened':
            object.__setattr__(self, 'policy', asdict(HardeningPolicy(**(self.policy or {}))))
        if self.policy is not None and self.runtime != 'hardened':
            raise ValueError('Resource settings require hardened Docker')
        if self.workload not in ('python', 'solen-java'):
            raise ValueError('Unknown workload')
        if self.scenario not in ('all', 'lifecycle', 'build', 'delay', 'isolation', 'crash', 'containment', 'deadline', 'recovery'):
            raise ValueError('Unknown scenario')
        if not self.image.strip():
            raise ValueError('Provide an image')

        regular = self.iterations
        crashes = self.crash_iterations
        if self.scenario == 'crash':
            if regular is not None and crashes is not None:
                raise ValueError('For crash, use either --iterations or --crash-iterations, not both')
            if regular is not None:
                crashes = regular
            regular = 0
        elif regular is None:
            regular = 20

        if crashes is None:
            crashes = 3 if self.scenario in ('all', 'crash') else 0

        if self.scenario != 'crash' and regular < 1:
            raise ValueError('--iterations must be positive')
        if self.scenario == 'crash' and crashes < 1:
            raise ValueError('The crash scenario requires at least one trial')
        if crashes < 0:
            raise ValueError('--crash-iterations cannot be negative')

        object.__setattr__(self, 'iterations', regular)
        object.__setattr__(self, 'crash_iterations', crashes)


@dataclass(frozen=True)
class ResourceSnapshot:
    """Instantaneous memory in bytes and cumulative CPU time in nanoseconds."""

    memory_bytes: int
    cpu_ns: int


@dataclass
class TrialResult:
    """One session. Optional observations stay None when unavailable or skipped."""

    scenario: str
    session_id: str | None = None
    pair: int | None = None
    resources: dict | None = None
    containment: dict | None = None
    deadline_exceeded: bool | None = None
    recovery: dict | None = None
    settings: dict | None = None
    idle: ResourceSnapshot | None = None
    after: ResourceSnapshot | None = None
    isolation: dict | None = None
    measurements: dict[str, float | int] = field(default_factory=dict)
    orphan_at_2s: bool | None = None
    removed: bool | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def cleanup_verified(self):
        return self.removed is True and (self.recovery is None or self.recovery.get('control_removed') is True)


@dataclass
class BenchmarkReport:
    """One run, including failed trials in execution order and the Docker environment."""

    config: BenchmarkConfig
    utc: str
    rows: list[TrialResult]
    environment: dict
    schema_version: int = 2
