"""Alternate runtime order within each pair and preserve both raw reports."""
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from uuid import uuid4

from benchmarks.models import BenchmarkConfig, BenchmarkReport
from benchmarks.reports import save
from benchmarks.service import BenchmarkService


def paired_changes(baseline, hardened):
    """Only matched, successful pairs contribute to the timing deltas."""
    deltas = {}
    for before, after in zip(baseline, hardened):
        if before.errors or after.errors or not before.cleanup_verified or not after.cleanup_verified:
            continue
        for key, value in before.measurements.items():
            if key.endswith('_ms') and key in after.measurements:
                deltas.setdefault(key, []).append(after.measurements[key] - value)
    return {key: dict(count=len(values), median_ms=median(values)) for key, values in deltas.items()}


def compare(config: BenchmarkConfig, output: Path, progress=None):
    """Pin the same local image for both engines. Stop both on uncertain cleanup."""
    service = BenchmarkService()
    restricted = BenchmarkConfig(config.image, runtime='hardened', scenario=config.scenario,
                                 workload=config.workload, iterations=config.iterations, crash_iterations=0)
    utc = datetime.now(timezone.utc).isoformat()
    directory = output / f'{config.workload}-{config.scenario}-{uuid4().hex[:8]}'
    order = []
    reports = {}
    with service.prepare(config) as baseline, service.prepare(restricted) as hardened:
        if baseline[1]['image_id'] != hardened[1]['image_id']:
            raise RuntimeError('Image changed between profiles')
        engines = {}
        for cfg, (engine, metadata) in [(config, baseline), (restricted, hardened)]:
            engines[cfg.runtime] = engine
            reports[cfg.runtime] = BenchmarkReport(cfg, utc, [], engine.observer.environment_info() | metadata)

        stop = False
        for pair in range(1, config.iterations + 1):
            runtimes = ('docker', 'hardened') if pair % 2 else ('hardened', 'docker')
            for runtime in runtimes:
                trial = engines[runtime].trial(config.scenario, config.workload)
                trial.pair = pair
                reports[runtime].rows.append(trial)
                order.append(runtime)
                if progress:
                    progress(len(order), config.iterations * 2, trial)
                if not trial.cleanup_verified:
                    stop = True
                    break
            if stop:
                break

    result = {'order': order, 'failed': 0}
    for runtime, report in reports.items():
        path, summary = save(report, directory / runtime)
        result[runtime] = str((path / 'report.json').relative_to(directory))
        result['failed'] += summary['failed']
    result['paired_deltas'] = paired_changes(reports['docker'].rows, reports['hardened'].rows)
    (directory / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    return directory, result
