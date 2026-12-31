from unittest.mock import Mock

import pytest

from benchmarks.cli import main
from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig


def test_lifecycle_does_not_run_build():
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    report = BenchmarkEngine(manager, observer).run(
        BenchmarkConfig('image', scenario='lifecycle', workload='solen-java', iterations=2)
    )
    assert len(report.rows) == 2
    assert all(trial.removed and not trial.errors for trial in report.rows)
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
    trial_result = BenchmarkEngine(manager, observer, interrupt).trial('crash')
    assert trial_result.errors == ['TimeoutError: readiness']
    assert trial_result.orphan_at_2s is None
    assert trial_result.removed
    manager.destroy.assert_called_once()


def test_invalid_cli_count():
    with pytest.raises(SystemExit) as exc:
        main(['run', '--iterations', '0'])
    assert exc.value.code == 2


def test_metrics_failure_preserves_error_and_cleans_up():
    manager, observer = Mock(), Mock()
    observer.sample_resources.side_effect = OSError('stats unavailable')
    observer.exists.return_value = False
    trial_result = BenchmarkEngine(manager, observer).trial('build')
    assert trial_result.errors == ['OSError: stats unavailable']
    assert trial_result.removed
    manager.destroy.assert_called_once_with(trial_result.session_id)


def test_wrong_timeout_control_is_a_failed_trial():
    manager, observer = Mock(), Mock()
    manager.execute.return_value = (0, '')
    observer.exists.return_value = False
    trial_result = BenchmarkEngine(manager, observer).trial('delay')
    assert trial_result.measurements['guard_exit'] == 0
    assert trial_result.errors == ['RuntimeError: guard returned 0']
    assert trial_result.removed


def test_orphan_observation_precedes_cleanup(monkeypatch):
    manager, observer = Mock(), Mock()
    manager.create_session.return_value = 'session'
    events = []
    manager.destroy.side_effect = lambda session_id: events.append('destroy')
    observer.exists.side_effect = lambda session_id: 'destroy' not in events
    monkeypatch.setattr('benchmarks.engine.sleep', lambda seconds: events.append(seconds))
    engine = BenchmarkEngine(manager, observer, lambda session_id: events.append('interrupt'))
    trial_result = engine.trial('crash')
    assert events == ['interrupt', 2, 'destroy']
    assert trial_result.orphan_at_2s is True
    assert trial_result.removed is True
    assert not trial_result.errors


@pytest.mark.parametrize(
    'scenario, args, regular, crashes',
    [
        ('all', [], 20, 3),
        ('all', ['--iterations', '5', '--crash-iterations', '0'], 5, 0),
        ('build', ['--iterations', '3'], 3, 0),
        ('build', ['--iterations', '3', '--crash-iterations', '2'], 3, 2),
        ('lifecycle', ['--iterations', '10', '--crash-iterations', '3'], 10, 3),
        ('crash', [], 0, 3),
        ('crash', ['--iterations', '5'], 0, 5),
        ('crash', ['--crash-iterations', '5'], 0, 5),
    ],
)
def test_cli_plan(monkeypatch, scenario, args, regular, crashes):
    run = Mock()
    monkeypatch.setattr('benchmarks.cli.run', run)
    main(['run', '--scenario', scenario, *args])
    config, _ = run.call_args.args
    assert BenchmarkEngine.build_trial_plan(config) == [scenario] * regular + ['crash'] * crashes


def test_conflicting_crash_counts_fail_before_docker(monkeypatch):
    manager = Mock()
    monkeypatch.setattr('benchmarks.service.DockerManager', manager)
    with pytest.raises(SystemExit) as error:
        main(['run', '--scenario', 'crash', '--iterations', '5', '--crash-iterations', '2'])
    assert error.value.code == 2
    manager.assert_not_called()


@pytest.mark.parametrize('failure', ['build', 'destroy'])
def test_confirmed_removal_allows_next_trial(failure):
    from benchmarks.scenarios import EXPECTED_SHA256

    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    manager.execute.return_value = (0, 'built\n')
    manager.read_file.return_value = EXPECTED_SHA256
    if failure == 'build':
        manager.read_file.side_effect = ['wrong', EXPECTED_SHA256]
    else:
        manager.destroy.side_effect = [OSError('lost response'), None]

    report = BenchmarkEngine(manager, observer).run(BenchmarkConfig('image', scenario='build', iterations=2))
    first, second = report.rows
    assert first.errors and first.removed
    assert not second.errors and second.removed
    assert manager.execute.call_count == 4
    assert {'first_ms', 'warm_ms'} <= second.measurements.keys()
