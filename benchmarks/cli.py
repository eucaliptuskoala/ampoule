import argparse
import sys
from pathlib import Path

import docker

from benchmarks.coordinator import IMAGE
from benchmarks.service import BenchmarkService
from benchmarks.comparison import compare
from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig, TrialResult


def print_plan(config: BenchmarkConfig) -> None:
    """Preview the same session sequence used by the engine."""
    plan = BenchmarkEngine.build_trial_plan(config)
    crashes = plan.count('crash')
    regular = len(plan) - crashes
    builds = config.scenario in ('all', 'build')
    workload = config.workload if builds else f'{config.workload} (image selection only)'

    controls = regular if config.scenario == 'recovery' else 0
    print(f'Runtime: {config.runtime}   Image: {config.image}')
    print(f'Scenario: {config.scenario}   Workload: {workload}')
    print(f'Regular trials: {regular}   Crash trials: {crashes}   Controls: {controls}   Total sessions: {len(plan)+controls}')
    if regular:
        print('Regular: create and inspect')
        if builds:
            print('  Gradle build and JAR execution twice' if workload == 'solen-java' else '  Python build twice')
        if config.scenario in ('all', 'isolation'):
            print('  Inspect process restrictions')
        if config.scenario in ('all', 'delay'):
            print('  Compare plain sleep and GNU timeout')
        if config.scenario in ('deadline','containment','recovery'):
            print(f'  Run {config.scenario} checks')
        print('  Remove and verify')
    if crashes:
        print('Crash: create, inspect, interrupt coordinator, observe at 2s, remove and verify')


def progress(index: int, total: int, trial_result: TrialResult) -> None:
    status = '; '.join(trial_result.errors) or 'ok'
    print(f'[{index}/{total}] {trial_result.scenario}: {status}', flush=True)


def run(config: BenchmarkConfig, output: Path) -> int:
    """Display results from the application service."""
    print_plan(config)
    directory, summary = BenchmarkService().run(config, output, progress)
    for key, stats in summary['metrics'].items():
        print(f'{key:16} median {stats["median"]:.3f}   p95 {stats["p95"]:.3f}')
    print(f'Cleanup verified: {summary["verified_removed"]}/{summary["successful"] + summary["failed"]}')
    if summary['crash_trials']:
        print(f'Present at 2s: {summary["orphans_at_2s"]}   Unknown: {summary["unknown_at_2s"]}')
    print(f'Report: {directory / "report.json"}')
    return int(bool(summary['failed']))


def main(argv=None):
    """Parse explicit counts separately from defaults resolved by BenchmarkConfig."""
    parser = argparse.ArgumentParser(prog='ampoule')
    commands = parser.add_subparsers(required=True, dest='action')
    comparison = commands.add_parser('compare', help='Alternate matched baseline and hardened trials')
    comparison.add_argument('--scenario', choices=['build', 'isolation', 'deadline', 'containment'], default='build')
    comparison.add_argument('--workload', choices=['python','solen-java'], default='python')
    comparison.add_argument('--iterations', type=int, default=20, help='Pairs of fresh sessions')
    comparison.add_argument('--image')
    comparison.add_argument('--output', type=Path, default=Path('results/docker-comparison'))
    command = commands.add_parser(
        'run',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""Every trial creates, inspects and removes a fresh sandbox.
  lifecycle  Only measure workspace creation and removal.
  build      Run the chosen workload twice and validate results.
  isolation  Read Linux process security fields.
  delay      Compare plain sleep and GNU timeout.
  crash      Kill a child coordinator and check presence after 2 seconds.
  recovery   Observe coordinator loss and a live control for 60 seconds.
  deadline   Run a finite delay with a 100 ms manager deadline on hardened Docker.
  containment  Check limits and run bounded resource probes on hardened Docker.
  all        Run build, isolation and delay together, then separate crash trials.

Examples:
  uv run python -m benchmarks.cli run --scenario build --workload solen-java --iterations 2
  uv run python -m benchmarks.cli run --scenario lifecycle --iterations 3 --crash-iterations 1
  uv run python -m benchmarks.cli run --scenario crash --iterations 2""",
    )
    command.add_argument('--runtime', choices=['docker','hardened'], default='docker')
    command.add_argument(
        '--scenario', choices=['all', 'lifecycle', 'build', 'delay', 'isolation', 'crash','containment','deadline','recovery'], default='all'
    )
    command.add_argument(
        '--workload',
        choices=['python', 'solen-java'],
        default='python',
        help='Select image and build program. Outside build/all only the image changes.',
    )
    command.add_argument('--image', help='Override the cached workload image')
    command.add_argument('--iterations', type=int, help='Main trials (default 20, or 3 for crash)')
    command.add_argument(
        '--crash-iterations',
        type=int,
        help='Extra crash trials (default 3 for all, otherwise 0). For crash use instead of --iterations.',
    )
    command.add_argument('--output', type=Path, default=Path('results'))
    for flag in ('memory-mib', 'cpus', 'pids', 'deadline-seconds'):
        command.add_argument('--'+flag, type=float if flag in ('cpus','deadline-seconds') else int,
                             help='Hardened profile override')
    args = vars(parser.parse_args(argv))
    output = args.pop('output')
    action = args.pop('action')
    if action == 'run':
        policy = {}
        for key in ('memory_mib','cpus','pids','deadline_seconds'):
            value = args.pop(key)
            if value is not None:
                policy[key] = value
        if args['scenario'] == 'deadline' and 'deadline_seconds' in policy:
            parser.error('The deadline experiment uses a fixed 100 ms threshold')
        if policy:
            args['policy'] = policy
    if args['image'] is None:
        args['image'] = IMAGE if args['workload'] == 'python' else 'ampoule-solen:8.14.3-jdk17'
    try:
        config = BenchmarkConfig(**args)
        if action == 'compare':
            print(f'{config.iterations} alternating pairs of {config.scenario} on {config.image}')
            directory, result = compare(config, output, progress)
            print(f'Comparison: {directory / "comparison.json"}')
            return int(bool(result['failed']))
        return run(config, output)
    except (OSError, ValueError, RuntimeError, docker.errors.DockerException) as error:
        parser.error(str(error))


if __name__ == '__main__':
    sys.exit(main())
