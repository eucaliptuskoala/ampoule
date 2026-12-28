from dataclasses import dataclass, field


@dataclass(frozen=True)
class BenchmarkConfig:
    image: str
    runtime: str = 'docker'
    iterations: int = 20
    crash_iterations: int = 3
    scenario: str = 'all'
    workload: str = 'python'

    def __post_init__(self):
        if self.workload not in ('python', 'solen-java'):
            raise ValueError('Unknown workload')
        if not self.image.strip() or self.iterations < 1 or self.crash_iterations < 0:
            raise ValueError('Provide an image, at least one trial and a non-negative crash count')
        if self.scenario not in ('all', 'lifecycle', 'build', 'delay', 'isolation', 'crash'):
            raise ValueError('Unknown scenario')
        if self.scenario == 'crash' and not self.crash_iterations:
            raise ValueError('The crash scenario needs at least one crash trial')


@dataclass(frozen=True)
class ResourceSnapshot:
    memory_bytes: int
    cpu_ns: int


@dataclass
class TrialResult:
    scenario: str
    session_id: str | None = None
    settings: dict | None = None
    idle: ResourceSnapshot | None = None
    after: ResourceSnapshot | None = None
    isolation: dict | None = None
    measurements: dict[str, float | int] = field(default_factory=dict)
    orphan_at_2s: bool | None = None
    removed: bool | None = None
    errors: list[str] = field(default_factory=list)


@dataclass
class BenchmarkReport:
    config: BenchmarkConfig
    utc: str
    rows: list[TrialResult]
    environment: dict
    schema_version: int = 1
