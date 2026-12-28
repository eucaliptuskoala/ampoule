import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median, quantiles
from uuid import uuid4

from benchmarks.models import BenchmarkReport


def statistics(values):
    p95 = quantiles(values, n=20, method='inclusive')[18] if len(values) > 1 else values[0]
    return dict(count=len(values), min=min(values), median=median(values), mean=mean(values), p95=p95, max=max(values))


def unique_observations(rows, field):
    observations = []
    for row in rows:
        value = getattr(row, field)
        if value is not None and value not in observations:
            observations.append(value)
    return observations


def summarize(rows):
    successful = [r for r in rows if not r.errors and r.removed is True]
    normal = [r for r in successful if r.scenario != 'crash']
    metrics = {}
    keys = sorted({key for row in normal for key in row.measurements if key.endswith('_ms')})
    for key in keys:
        values = [r.measurements[key] for r in normal if key in r.measurements]
        if values:
            metrics[key] = statistics(values)

    builds = [r for r in normal if r.idle and r.after]
    if builds:
        metrics['cpu_ns'] = statistics([r.after.cpu_ns - r.idle.cpu_ns for r in builds])
        metrics['idle_bytes'] = statistics([r.idle.memory_bytes for r in builds])
        metrics['after_bytes'] = statistics([r.after.memory_bytes for r in builds])

    crashes = [r.orphan_at_2s for r in rows if r.scenario == 'crash']
    known = [value for value in crashes if value is not None]
    return {
        'metrics': metrics,
        'settings': unique_observations(rows, 'settings'),
        'isolation': unique_observations(rows, 'isolation'),
        'successful': len(successful),
        'failed': len(rows) - len(successful),
        'verified_removed': sum(r.removed is True for r in rows),
        'cleanup_unknown': sum(r.removed is None for r in rows),
        'crash_trials': len(crashes),
        'orphans_at_2s': sum(known),
        'unknown_at_2s': len(crashes) - len(known),
        'orphan_rate': sum(known) / len(known) if known else None,
    }


def revision():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=Path(__file__).parent, text=True, stderr=subprocess.DEVNULL)

    try:
        return {'commit': git('rev-parse', 'HEAD').strip(), 'dirty': bool(git('status', '--porcelain'))}
    except (OSError, subprocess.CalledProcessError):
        return {'commit': None, 'dirty': None}


def save(report: BenchmarkReport, output: Path):
    run_id = report.utc[:19].replace(':', '-') + '-' + uuid4().hex[:8]
    directory = output / run_id
    directory.mkdir(parents=True)
    metadata = asdict(report)
    samples = metadata.pop('rows')
    metadata.update(run_id=run_id, summary=summarize(report.rows), samples='samples.json')
    for name, data in [('samples', samples), ('report', metadata)]:
        (directory / f'{name}.json').write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    return directory, metadata['summary']
