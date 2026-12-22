"""Tests for the web site's stored login."""

import stat
from pathlib import Path

import pytest

from oris.web_login import WebLogin


def test_the_password_set_is_the_only_one_accepted(tmp_path: Path) -> None:
    login = WebLogin(tmp_path / "web-login.json")
    login.set_password("correct horse")

    assert login.check("correct horse")
    assert not login.check("wrong horse")


def test_a_password_cannot_be_replaced_through_setup(tmp_path: Path) -> None:
    """The setup page must not hand control to whoever reaches it next."""
    login = WebLogin(tmp_path / "web-login.json")
    login.set_password("correct horse")

    with pytest.raises(PermissionError):
        login.set_password("another horse")
    assert login.check("correct horse")


def test_a_short_password_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        WebLogin(tmp_path / "web-login.json").set_password("short")


def test_the_stored_login_is_readable_only_by_its_owner(tmp_path: Path) -> None:
    path = tmp_path / "web-login.json"
    WebLogin(path).set_password("correct horse")

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert "correct horse" not in path.read_text()


def test_the_signing_key_survives_a_restart(tmp_path: Path) -> None:
    """Otherwise every restart would log every device out."""
    path = tmp_path / "web-login.json"
    first = WebLogin(path)
    first.set_password("correct horse")

    assert WebLogin(path).secret_key == first.secret_key


def test_a_reset_removes_the_password_and_the_signing_key(tmp_path: Path) -> None:
    path = tmp_path / "web-login.json"
    first = WebLogin(path)
    first.set_password("correct horse")
    first.reset()

    after = WebLogin(path)
    assert not after.has_password()
    assert after.secret_key != first.secret_key
