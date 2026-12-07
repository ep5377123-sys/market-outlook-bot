import pytest

import outlook


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    delays = []
    monkeypatch.setattr(outlook.time, "sleep", delays.append)
    return delays
