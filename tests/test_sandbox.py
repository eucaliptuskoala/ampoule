import io
import tarfile
from unittest.mock import MagicMock
import pytest

from sandbox.docker_manager import DockerManager


def test_mock_sandbox_lifecycle(mock_sandbox):
    sb = mock_sandbox
    session_id = sb.create_session()
    assert session_id is not None

    sb.write_file(session_id, 'src/main/java/App.java', 'public class App {}')
    content = sb.read_file(session_id, 'src/main/java/App.java')
    assert content == 'public class App {}'

    code, output = sb.execute(session_id, 'echo hello')
    assert code == 0

    archive_bytes = sb.get_archive(session_id)
    assert len(archive_bytes) > 0

    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode='r:gz') as tar:
        names = tar.getnames()
        assert any('App.java' in name for name in names)

    sb.destroy(session_id)
    assert session_id not in sb.sessions


def test_docker_sandbox_availability(monkeypatch):
    from docker.errors import DockerException

    # When docker daemon responds to ping
    mock_client = MagicMock()
    mock_client.ping.return_value = True
    monkeypatch.setattr('docker.from_env', lambda: mock_client)
    dm = DockerManager(image='gradle:8.7-jdk21')
    assert dm.is_available() is True

    # When docker daemon is not available
    def mock_fail():
        raise DockerException('Docker is not running')

    monkeypatch.setattr('docker.from_env', mock_fail)
    dm_unavailable = DockerManager(image='gradle:8.7-jdk21')
    assert dm_unavailable.is_available() is False


def test_docker_manager_create_session_and_execute(monkeypatch):
    mock_container = MagicMock()
    mock_container.id = 'container-123'
    mock_container.exec_run.side_effect = [
        (0, b''),
        (0, b'BUILD SUCCESSFUL\n'),
        (1, None),
    ]

    mock_client = MagicMock()
    mock_client.containers.run.return_value = mock_container
    mock_client.containers.get.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    session_id = dm.create_session()

    assert session_id == 'container-123'
    mock_client.containers.run.assert_called_once_with(
        image='gradle:8.7-jdk21',
        command='tail -f /dev/null',
        working_dir='/app',
        detach=True,
        tty=True,
    )

    code, out = dm.execute(session_id, 'gradle build')
    assert code == 0
    assert out == 'BUILD SUCCESSFUL\n'

    err_code, err_out = dm.execute(session_id, 'false')
    assert err_code == 1
    assert err_out == ''


def test_docker_manager_write_and_read_file(monkeypatch):
    mock_container = MagicMock()
    captured_streams = []

    def fake_put_archive(dest, stream):
        captured_streams.append((dest, stream.read()))

    mock_container.put_archive.side_effect = fake_put_archive
    mock_container.exec_run.side_effect = [
        (0, b'public class App {}'),
        (1, b'No such file'),
    ]

    mock_client = MagicMock()
    mock_client.containers.get.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    dm.write_file('c1', '/app/src/main/java/App.java', 'public class App {}')

    assert len(captured_streams) == 1
    dest, tar_bytes = captured_streams[0]
    assert dest == '/app'
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode='r') as tar:
        member = tar.getmember('src/main/java/App.java')
        assert member.mode == 0o644
        assert tar.extractfile(member).read().decode('utf-8') == 'public class App {}'

    assert dm.read_file('c1', 'src/main/java/App.java') == 'public class App {}'
    assert dm.read_file('c1', 'missing.java') is None


def test_docker_manager_get_archive_and_destroy(monkeypatch):
    # Inner .tar.gz payload wrapped in an outer tar stream (Docker get_archive format)
    inner_gz = b'\x1f\x8b\x08\x00fake-gzip-bytes'
    outer_buf = io.BytesIO()
    with tarfile.open(fileobj=outer_buf, mode='w') as tar:
        info = tarfile.TarInfo(name='project.tar.gz')
        info.size = len(inner_gz)
        tar.addfile(info, io.BytesIO(inner_gz))
    outer_bytes = outer_buf.getvalue()

    mock_container = MagicMock()
    mock_container.get_archive.side_effect = [
        ([outer_bytes[:10], outer_bytes[10:]], {}),
        ([b'raw-bytes'], {}),
    ]

    mock_client = MagicMock()
    mock_client.containers.get.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    assert dm.get_archive('c1', '/tmp/project.tar.gz') == inner_gz
    assert dm.get_archive('c1', '/tmp/raw.tar') == b'raw-bytes'

    dm.destroy('c1')
    mock_container.remove.assert_called_once_with(force=True)


def test_docker_manager_destroy_not_found_and_transient_error(monkeypatch):
    from docker.errors import APIError, NotFound

    mock_container = MagicMock()
    mock_client = MagicMock()
    mock_client.containers.get.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')

    # Already removed container (NotFound) succeeds quietly
    mock_client.containers.get.side_effect = NotFound('No such container')
    dm.destroy('missing-container')

    mock_client.containers.get.side_effect = None
    mock_container.remove.side_effect = NotFound('Already gone')
    dm.destroy('already-gone')

    # Transient Docker API error raises so Saga unwinds and logs retry
    mock_container.remove.side_effect = APIError('Daemon busy')
    with pytest.raises(APIError, match='Daemon busy'):
        dm.destroy('busy-container')


def test_docker_manager_methods_fail_when_unavailable(monkeypatch):
    from docker.errors import DockerException

    monkeypatch.setattr('docker.from_env', lambda: (_ for _ in ()).throw(DockerException('daemon down')))
    dm = DockerManager(image='gradle:8.7-jdk21')

    with pytest.raises(RuntimeError, match='Docker daemon is unavailable'):
        dm.create_session()
    with pytest.raises(RuntimeError, match='Docker daemon is unavailable'):
        dm.execute('any-session', 'echo hi')
    with pytest.raises(RuntimeError, match='Docker daemon is unavailable'):
        dm.write_file('any-session', 'App.java', 'class App {}')
    with pytest.raises(RuntimeError, match='Docker daemon is unavailable'):
        dm.read_file('any-session', 'App.java')
    with pytest.raises(RuntimeError, match='Docker daemon is unavailable'):
        dm.get_archive('any-session', '/tmp/project.tar.gz')

    # destroy should safely no-op when Docker is unavailable
    dm.destroy('any-session')


def test_docker_manager_close_releases_client_and_is_idempotent(monkeypatch):
    mock_client = MagicMock()
    mock_client.ping.return_value = True
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    assert dm.is_available() is True

    dm.close()
    mock_client.close.assert_called_once()
    assert dm.client is None

    # Second close must safely no-op without raising
    dm.close()


def test_docker_manager_create_session_exec_failure_removes_container(monkeypatch):
    mock_container = MagicMock()
    mock_container.id = 'half-created-container'
    mock_container.exec_run.side_effect = RuntimeError('mkdir failed')

    mock_client = MagicMock()
    mock_client.containers.run.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    with pytest.raises(RuntimeError, match='mkdir failed'):
        dm.create_session()

    mock_container.remove.assert_called_once_with(force=True)


def test_docker_manager_create_session_nonzero_mkdir_removes_container(monkeypatch):
    mock_container = MagicMock()
    mock_container.id = 'mkdir-exit-fail'
    mock_container.exec_run.return_value = (1, b'permission denied')

    mock_client = MagicMock()
    mock_client.containers.run.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')
    with pytest.raises(RuntimeError, match='exit code 1'):
        dm.create_session()

    mock_container.remove.assert_called_once_with(force=True)


def test_docker_manager_create_session_retries_transient_remove_and_logs_persistent_failure(
    monkeypatch, caplog
):
    from docker.errors import APIError, NotFound

    mock_container = MagicMock()
    mock_container.id = 'half-dead-123'
    mock_container.exec_run.return_value = (1, b'permission denied')

    mock_client = MagicMock()
    mock_client.containers.run.return_value = mock_container
    monkeypatch.setattr('docker.from_env', lambda: mock_client)

    dm = DockerManager(image='gradle:8.7-jdk21')

    # Case 1: 1st remove raises transient APIError, 2nd succeeds
    mock_container.remove.side_effect = [APIError('Daemon busy'), None]
    with pytest.raises(RuntimeError, match='exit code 1'):
        dm.create_session()
    assert mock_container.remove.call_count == 2

    # Case 2: both remove attempts fail -> retries once and logs container ID at ERROR
    mock_container.remove.reset_mock()
    mock_container.remove.side_effect = [APIError('Busy 1'), APIError('Busy 2')]
    with caplog.at_level('ERROR'):
        with pytest.raises(RuntimeError, match='exit code 1'):
            dm.create_session()
    assert mock_container.remove.call_count == 2
    assert 'half-dead-123' in caplog.text

    # Case 3: NotFound treated as already cleaned up without retries or errors
    mock_container.remove.reset_mock()
    mock_container.remove.side_effect = NotFound('Already gone')
    caplog.clear()
    with caplog.at_level('ERROR'):
        with pytest.raises(RuntimeError, match='exit code 1'):
            dm.create_session()
    assert mock_container.remove.call_count == 1
    assert caplog.text == ''


def test_docker_manager_requires_explicit_image():
    with pytest.raises(ValueError, match='explicit container image'):
        DockerManager(image='')


def test_archive_utils_path_and_tar_helpers():
    from utils.archive import (
        build_single_file_tar,
        extract_archive_member,
        normalize_sandbox_path,
        sanitize_archive_stem,
        sanitize_gradle_name,
    )

    assert normalize_sandbox_path('/app/src/Main.java') == 'src/Main.java'
    assert normalize_sandbox_path('src/Main.java') == 'src/Main.java'
    assert normalize_sandbox_path('/app') == 'app'
    assert normalize_sandbox_path('/') == ''
    assert normalize_sandbox_path('/etc/passwd') == 'etc/passwd'
    assert sanitize_archive_stem('../../etc/passwd') == 'etc-passwd'
    assert sanitize_archive_stem('...') == 'project'
    assert len(sanitize_archive_stem('a' * 500)) == 80
    assert sanitize_gradle_name("Ivan's App/v2") == 'ivan-s-app-v2'

    tar_buf = build_single_file_tar('src/Main.java', 'class Main {}')
    with tarfile.open(fileobj=tar_buf, mode='r') as tar:
        member = tar.getmember('src/Main.java')
        assert member.mode == 0o644
        assert tar.extractfile(member).read() == b'class Main {}'

    inner = b'payload-bytes'
    outer = build_single_file_tar('project.tar.gz', 'payload-bytes').getvalue()
    assert extract_archive_member([outer], '/tmp/project.tar.gz') == inner
    assert extract_archive_member([b'abc', b'def'], '/tmp/raw.tar') == b'abcdef'
