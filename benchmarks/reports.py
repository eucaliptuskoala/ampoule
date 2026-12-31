import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median, quantiles
from uuid import uuid4

from benchmarks.models import BenchmarkReport, TrialResult


def statistics(values):
    """Interpolate the inclusive p95. A single observation is its own percentile."""
    p95 = quantiles(values, n=20, method='inclusive')[18] if len(values) > 1 else values[0]
    return dict(count=len(values), min=min(values), median=median(values), mean=mean(values), p95=p95, max=max(values))


def unique_observations(trial_results, field):
    observations = []
    for trial in trial_results:
        value = getattr(trial, field)
        if value is not None and value not in observations:
            observations.append(value)
    return observations


def summarize(trial_results: list[TrialResult]) -> dict:
    """Use successful regular trials for latency and all known crash observations for orphan rate."""
    successful_trials = [trial for trial in trial_results if not trial.errors and trial.removed is True]
    regular_trials = [trial for trial in successful_trials if trial.scenario not in ('crash', 'recovery', 'deadline')]
    metrics = {}
    duration_keys = set()
    for trial in regular_trials:
        duration_keys.update(key for key in trial.measurements if key.endswith('_ms'))

    for key in sorted(duration_keys):
        values = [trial.measurements[key] for trial in regular_trials if key in trial.measurements]
        if values:
            metrics[key] = statistics(values)

    # CPU is cumulative. Keep the two memory snapshots separate.
    measured_trials = [trial for trial in regular_trials if trial.idle and trial.after]
    if measured_trials:
        metrics['cpu_ns'] = statistics([trial.after.cpu_ns - trial.idle.cpu_ns for trial in measured_trials])
        metrics['idle_bytes'] = statistics([trial.idle.memory_bytes for trial in measured_trials])
        metrics['after_bytes'] = statistics([trial.after.memory_bytes for trial in measured_trials])

    crash_observations = [trial.orphan_at_2s for trial in trial_results if trial.scenario in ('crash', 'recovery')]
    known_observations = [value for value in crash_observations if value is not None]
    recoveries = [trial.recovery or {} for trial in trial_results if trial.scenario == 'recovery']
    peaks = [trial.resources['memory.peak'] for trial in regular_trials
             if trial.resources and trial.resources.get('memory.peak') is not None]
    if peaks:
        metrics['peak_bytes'] = statistics(peaks)
    return {
        'recovery_trials': len(recoveries),
        'automatically_recovered': sum(item.get('automatic_recovery') is True for item in recoveries),
        'recovery_unknown': sum(item.get('automatic_recovery') is None for item in recoveries),
        'fallback_cleanup': sum(item.get('fallback_cleanup') is True for item in recoveries),
        'active_controls_survived': sum(item.get('active_session_survived') is True for item in recoveries),
        'deadlines_exceeded': sum(trial.deadline_exceeded is True for trial in trial_results),
        'metrics': metrics,
        'settings': unique_observations(trial_results, 'settings'),
        'isolation': unique_observations(trial_results, 'isolation'),
        'successful': len(successful_trials),
        'failed': len(trial_results) - len(successful_trials),
        'verified_removed': sum(trial.removed is True for trial in trial_results),
        'cleanup_unknown': sum(trial.removed is None for trial in trial_results),
        'crash_trials': len(crash_observations),
        'orphans_at_2s': sum(known_observations),
        'unknown_at_2s': len(crash_observations) - len(known_observations),
        'orphan_rate': sum(known_observations) / len(known_observations) if known_observations else None,
    }


def revision():
    """Capture source provenance when running inside a Git checkout."""

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=Path(__file__).parent, text=True, stderr=subprocess.DEVNULL)

    try:
        return {'commit': git('rev-parse', 'HEAD').strip(), 'dirty': bool(git('status', '--porcelain'))}
    except (OSError, subprocess.CalledProcessError):
        return {'commit': None, 'dirty': None}


def save(report: BenchmarkReport, output: Path):
    """Write raw trials and summary to a new directory after the run, without checkpoints."""
    run_id = report.utc[:19].replace(':', '-') + '-' + uuid4().hex[:8]
    directory = output / run_id
    directory.mkdir(parents=True)
    metadata = asdict(report)
    samples = metadata.pop('rows')
    metadata.update(run_id=run_id, summary=summarize(report.rows), samples='samples.json')
    for name, data in [('samples', samples), ('report', metadata)]:
        (directory / f'{name}.json').write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    return directory, metadata['summary']
