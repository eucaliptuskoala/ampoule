import os
from unittest.mock import Mock

import pytest

from sandbox.reaper import LABEL, Lease, sweep


@pytest.mark.parametrize('foreign,expired,locked,removed', [
    (False, True, False, True),
    (True, True, False, False),
    (False, False, False, False),
    (False, True, True, False),
])
def test_only_expired_unlocked_owned_sessions_are_removed(tmp_path, foreign, expired, locked, removed):
    session_id = 'a' * 64
    client = Mock()
    container = client.containers.get.return_value
    container.id = session_id
    container.labels = {LABEL: 'another-run' if foreign else tmp_path.name}
    lease = Lease(tmp_path, session_id)
    if not locked:
        lease.release()
    try:
        path = tmp_path / session_id
        if expired:
            os.utime(path, (1, 1))
        sweep(client, tmp_path)
        assert container.remove.called is removed
        assert path.exists() is not removed
    finally:
        if locked:
            lease.release()


def test_daemon_error_preserves_lease_for_retry(tmp_path):
    path = tmp_path / ('f' * 64)
    path.touch()
    os.utime(path, (1, 1))
    client = Mock()
    client.containers.get.side_effect = OSError('offline')
    sweep(client, tmp_path)
    assert path.exists()
