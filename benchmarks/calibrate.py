"""Run the five fixed Solen pilot profiles, retaining failed attempts."""
from pathlib import Path
from benchmarks.models import BenchmarkConfig
from benchmarks.service import BenchmarkService

if __name__ == '__main__':
    for memory, cpus in [(1024, 4), (1024, 2), (1024, 1), (512, 1), (256, 1)]:
        config = BenchmarkConfig('ampoule-solen:8.14.3-jdk17', runtime='hardened',
            workload='solen-java', scenario='build', iterations=3,
            policy={'memory_mib':memory, 'cpus':cpus})
        directory, summary = BenchmarkService().run(config, Path('results/docker-comparison/calibration'))
        print(memory, cpus, directory, summary['successful'], flush=True)
        if summary['verified_removed'] != 3:
            raise SystemExit('Pilot cleanup incomplete')
