import json

from benchmarks.models import BenchmarkConfig, BenchmarkReport, TrialResult
from benchmarks.reports import save, summarize


def test_raw_data_preserved_and_failed_trials_excluded(tmp_path):
    rows = [
        TrialResult('all', removed=True, measurements={'start_ms': 10}, isolation={'Seccomp': '2'}),
        TrialResult('all', removed=True, measurements={'start_ms': 100}, errors=['bad build']),
        TrialResult('crash', removed=True, measurements={'start_ms': 200}, orphan_at_2s=True),
    ]
    report = BenchmarkReport(BenchmarkConfig('image'), '2026-12-13T00:00:00Z', rows, {})
    path, summary = save(report, tmp_path)
    assert path != save(report, tmp_path)[0]
    saved = json.loads((path / 'report.json').read_text())
    assert saved['summary'] == summary
    assert summary['metrics']['start_ms']['median'] == 10
    assert summary['isolation'] == [{'Seccomp': '2'}]
    assert summary['failed'] == 1
    assert summary['orphan_rate'] == 1
    assert summary['verified_removed'] == 3
    assert json.loads((path / saved['samples']).read_text())[1]['errors'] == ['bad build']


def test_unknown_is_not_success():
    summary = summarize([TrialResult('crash', errors=['observer unavailable'])])
    assert summary['metrics'] == {}
    assert summary['unknown_at_2s'] == 1
    assert summary['orphan_rate'] is None
    assert summary['cleanup_unknown'] == 1
