import logging

from app.core.logging import configure_logging


def test_configure_logging_sets_level_and_format(monkeypatch):
    received = {}
    monkeypatch.setattr(logging, "basicConfig", lambda **kwargs: received.update(kwargs))

    configure_logging()

    assert received["level"] == logging.INFO
    assert "%(name)s" in received["format"]
