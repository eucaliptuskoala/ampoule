import io
import tarfile
import os

import pytest

from benchmarks.baseline import IMAGE
from benchmarks.engine import BenchmarkEngine
from benchmarks.reports import statistics
from benchmarks.observer import DockerObserver
from sandbox.docker_manager import DockerManager


def test_percentiles():
    assert statistics(list(range(101)))['p95'] == 95


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('AMPOULE_DOCKER') != '1', reason='requires Docker')
@pytest.mark.parametrize('adapter', [DockerManager])
def test_runtime_contract(adapter):
    manager = adapter(os.getenv('AMPOULE_IMAGE', IMAGE))
    try:
        sid = manager.create_session()
        try:
            manager.write_file(sid, 'hello.txt', 'hello')
            assert manager.read_file(sid, 'hello.txt') == 'hello'
            assert manager.read_file(sid, 'absent') is None
            assert manager.execute(sid, 'pwd') == (0, '/app\n')
            assert manager.execute(sid, 'false')[0] != 0
            archive = manager.get_archive(sid, '/app/hello.txt')
            with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                assert files.extractfile('hello.txt').read() == b'hello'
        finally:
            manager.destroy(sid)
        assert not DockerObserver(manager.client).exists(sid)
        manager.destroy(sid)
    finally:
        manager.close()


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('AMPOULE_DOCKER') != '1', reason='requires Docker')
def test_observed_trial():
    manager = DockerManager(os.getenv('AMPOULE_IMAGE', IMAGE))
    try:
        observer = DockerObserver(manager.client)
        assert observer.environment_info()['Architecture']
        result = BenchmarkEngine(manager, observer).trial('all')
        assert not result.errors
        assert result.removed
        assert result.after.cpu_ns >= result.idle.cpu_ns
        assert all(result.isolation.values())
        assert result.measurements['guard_exit'] == 124
    finally:
        manager.close()
