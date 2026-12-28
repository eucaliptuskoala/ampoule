from unittest.mock import Mock

import pytest
from docker.errors import DockerException, NotFound

from benchmarks.engine import BenchmarkEngine
from benchmarks.models import BenchmarkConfig
from benchmarks.observer import DockerObserver
from workloads.isolation import parse_status


def test_observation_failure_is_not_removal():
    client = Mock()
    observer = DockerObserver(client)
    assert observer.exists('id')
    client.containers.get.side_effect = NotFound('missing')
    assert not observer.exists('id')
    client.containers.get.side_effect = DockerException('unavailable')
    with pytest.raises(DockerException):
        observer.exists('id')


def test_missing_security_field_is_unknown():
    assert parse_status('Name: python\nCapEff: 0000\nSeccomp: 2') == {
        'CapEff': '0000', 'CapBnd': None, 'Seccomp': '2', 'NoNewPrivs': None,
    }


def test_invalid_config():
    with pytest.raises(ValueError):
        BenchmarkConfig(image='python', iterations=0)


def test_wrong_checksum_still_cleans_up():
    manager = Mock()
    manager.execute.return_value = (0, 'built\n')
    manager.read_file.return_value = 'wrong'
    result = BenchmarkEngine(manager, Mock()).trial('build')
    assert 'checksum' in result.errors[0]
    manager.destroy.assert_called_once_with(manager.create_session.return_value)
