import argparse
import platform
import sys
from functools import partial
from pathlib import Path

import docker

from benchmarks.baseline import IMAGE, interrupt_coordinator
from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig
from benchmarks.observer import DockerObserver
from benchmarks.reports import revision, save
from sandbox.docker_manager import DockerManager


def progress(index, total, row):
    status = '; '.join(row.errors) or 'ok'
    print(f'[{index}/{total}] {row.scenario}: {status}', flush=True)


def run(config, output):
    manager = DockerManager(config.image)
    try:
        if not manager.is_available():
            raise RuntimeError(f'Docker unavailable: {manager.init_error}')
        image = manager.client.images.get(config.image)
        manager.image = image.id
        metadata = dict(image_id=image.id, digests=image.attrs.get('RepoDigests') or [],
                        git=revision(), python=platform.python_version(), docker_sdk=docker.__version__)
        engine = BenchmarkEngine(manager, DockerObserver(manager.client), partial(interrupt_coordinator, image.id))
        report = engine.run(config, progress)
        report.environment.update(metadata)
    finally:
        manager.close()

    directory, summary = save(report, output)
    for key, stats in summary['metrics'].items():
        print(f"{key:16} median {stats['median']:.3f}   p95 {stats['p95']:.3f}")
    print(f"Cleanup verified: {summary['verified_removed']}/{len(report.rows)}")
    if summary['crash_trials']:
        print(f"Present at 2s: {summary['orphans_at_2s']}   Unknown: {summary['unknown_at_2s']}")
    print(f'Report: {directory / "report.json"}')
    return int(bool(summary['failed']))


def main(argv=None):
    parser = argparse.ArgumentParser(prog='ampoule')
    command = parser.add_subparsers(required=True).add_parser('run')
    command.add_argument('--runtime', choices=['docker'], default='docker')
    command.add_argument('--scenario', choices=['all', 'lifecycle', 'build', 'delay', 'isolation', 'crash'], default='all')
    command.add_argument('--workload', choices=['python', 'solen-java'], default='python')
    command.add_argument('--image', help='Override the cached workload image')
    command.add_argument('--iterations', type=int, default=20, help='Regular trials')
    command.add_argument('--crash-iterations', type=int, default=3, help='Additional crash trials for all or crash')
    command.add_argument('--output', type=Path, default=Path('results'))
    args = vars(parser.parse_args(argv))
    output = args.pop('output')
    if args['image'] is None:
        args['image'] = IMAGE if args['workload'] == 'python' else 'ampoule-solen:8.14.3-jdk17'
    try:
        return run(BenchmarkConfig(**args), output)
    except (OSError, ValueError, RuntimeError, docker.errors.DockerException) as error:
        parser.error(str(error))


if __name__ == '__main__':
    sys.exit(main())
