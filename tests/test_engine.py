from unittest.mock import Mock

import pytest

from benchmarks.cli import main
from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig


def test_lifecycle_does_not_run_build():
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    report = BenchmarkEngine(manager, observer).run(BenchmarkConfig('image', scenario='lifecycle', iterations=2))
    assert len(report.rows) == 2
    assert all(r.removed and not r.errors for r in report.rows)
    manager.execute.assert_not_called()


@pytest.mark.parametrize('outcome', [True, OSError('daemon offline')])
def test_unconfirmed_cleanup_stops_run(outcome):
    manager, observer = Mock(), Mock()
    observer.exists.side_effect = [outcome]
    report = BenchmarkEngine(manager, observer).run(BenchmarkConfig('image', scenario='lifecycle'))
    assert len(report.rows) == 1
    assert report.rows[0].errors
    assert report.rows[0].removed is (False if outcome is True else None)
    manager.destroy.assert_called_once()


def test_crash_timeout_still_cleans_up():
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    interrupt = Mock(side_effect=TimeoutError('readiness'))
    row = BenchmarkEngine(manager, observer, interrupt).trial('crash')
    assert row.errors == ['TimeoutError: readiness']
    assert row.orphan_at_2s is None
    assert row.removed
    manager.destroy.assert_called_once()


def test_invalid_cli_count():
    with pytest.raises(SystemExit) as exc:
        main(['run', '--iterations', '0'])
    assert exc.value.code == 2


def test_metrics_failure_preserves_error_and_cleans_up():
    manager, observer = Mock(), Mock()
    observer.sample_resources.side_effect = OSError('stats unavailable')
    observer.exists.return_value = False
    row = BenchmarkEngine(manager, observer).trial('build')
    assert row.errors == ['OSError: stats unavailable']
    assert row.removed
    manager.destroy.assert_called_once_with(row.session_id)


def test_wrong_timeout_control_is_a_failed_trial():
    manager, observer = Mock(), Mock()
    manager.execute.return_value = (0, '')
    observer.exists.return_value = False
    row = BenchmarkEngine(manager, observer).trial('delay')
    assert row.measurements['guard_exit'] == 0
    assert row.errors == ['RuntimeError: guard returned 0']
    assert row.removed


def test_orphan_observation_precedes_cleanup(monkeypatch):
    manager, observer = Mock(), Mock()
    manager.create_session.return_value = 'session'
    events = []
    manager.destroy.side_effect = lambda sid: events.append('destroy')
    observer.exists.side_effect = lambda sid: 'destroy' not in events
    monkeypatch.setattr('benchmarks.engine.sleep', lambda seconds: events.append(seconds))
    engine = BenchmarkEngine(manager, observer, lambda sid: events.append('interrupt'))
    row = engine.trial('crash')
    assert events == ['interrupt', 2, 'destroy']
    assert row.orphan_at_2s is True
    assert row.removed is True
    assert not row.errors
