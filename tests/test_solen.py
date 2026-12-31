import os
from unittest.mock import Mock

import pytest

from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig, TrialResult
from benchmarks.observer import DockerObserver
from benchmarks.reports import summarize
from benchmarks.scenarios import run_solen_build
from sandbox.docker_manager import DockerManager
from workloads import solen


def test_solen_checks_both_builds_and_separates_timings():
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    observer.sample_resources.return_value = None
    observer.resources.return_value = {}
    manager.execute.side_effect = [(0, '> Task :compileJava\n'), (0, solen.EXPECTED)] * 2
    config = BenchmarkConfig('image', workload='solen-java', scenario='build', iterations=1)
    report = BenchmarkEngine(manager, observer).run(config)
    assert not report.rows[0].errors
    assert [call.args[1] for call in manager.execute.call_args_list] == [solen.BUILD, solen.RUN] * 2
    assert set(summarize(report.rows)['metrics']) == {
        'start_ms', 'first_gradle_ms', 'first_jar_ms', 'repeat_gradle_ms', 'repeat_jar_ms', 'destroy_ms',
    }


@pytest.mark.parametrize('bad_result', [
    [(0, '> Task :compileJava UP-TO-DATE')],
    [(1, 'failed')],
    [(0, '> Task :compileJava'), (0, 'incorrect timeline')],
])
def test_bad_repeat_is_rejected_and_cleaned_up(bad_result):
    manager, observer = Mock(), Mock()
    observer.exists.return_value = False
    manager.execute.side_effect = [(0, '> Task :compileJava'), (0, solen.EXPECTED)] + bad_result
    trial_result = BenchmarkEngine(manager, observer).trial('build', 'solen-java')
    assert 'repeat' in trial_result.errors[0]
    assert trial_result.removed
    manager.destroy.assert_called_once_with(trial_result.session_id)


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('AMPOULE_SOLEN') != '1', reason='requires local Solen Docker image')
def test_solen_without_network():
    manager = DockerManager('ampoule-solen:8.14.3-jdk17')
    try:
        container = manager.client.containers.create(
            manager.image, 'tail -f /dev/null', working_dir='/app', network_mode='none',
        )
        try:
            container.start()
            observer = DockerObserver(manager.client)
            assert observer.inspect(container.id)['NetworkMode'] == 'none'
            trial_result = TrialResult('build', session_id=container.id)
            run_solen_build(manager, observer, trial_result)
            assert trial_result.measurements['repeat_jar_ms'] > 0
        finally:
            manager.destroy(container.id)
        assert not observer.exists(container.id)
    finally:
        manager.close()
