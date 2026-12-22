"""Tests for the LaunchDaemon management behind `orisctl`."""

from dataclasses import replace
from pathlib import Path

import pytest

from oris import launch_agent
from oris.launch_agent import (
    LAUNCH_DAEMONS,
    LaunchAgentPaths,
    domain_target,
    label_for,
    service_target,
)

SERVICE_ACTIONS = (
    launch_agent.start,
    launch_agent.stop,
    launch_agent.install,
    launch_agent.uninstall,
)


@pytest.fixture
def paths(tmp_path: Path) -> LaunchAgentPaths:
    return LaunchAgentPaths.from_project_root(
        tmp_path, "scheduler", user="bot", group="staff"
    )


@pytest.mark.parametrize("action", SERVICE_ACTIONS, ids=lambda f: f.__name__)
def test_every_action_that_changes_the_job_refuses_without_root(
    action, paths, monkeypatch
) -> None:
    """Bootstrapping, booting out and kickstarting all address the system domain.

    Only `install` and `uninstall` write the plist, but all four change a job
    that belongs to root, so all four have to say so rather than letting
    `launchctl` fail with a called-process traceback.
    """
    monkeypatch.setattr(launch_agent.os, "geteuid", lambda: 501)
    ran: list[list[str]] = []
    monkeypatch.setattr(
        launch_agent.subprocess, "run", lambda command, **_: ran.append(command)
    )

    with pytest.raises(PermissionError) as failure:
        action(paths)

    assert "Re-run with sudo" in str(failure.value)
    assert ran == [], "launchctl must not be reached before the check"


@pytest.mark.parametrize("action", SERVICE_ACTIONS, ids=lambda f: f.__name__)
def test_the_refusal_separates_the_domain_from_the_service_account(
    action, paths, monkeypatch
) -> None:
    """A service running as an unprivileged account still needs root to manage.

    This is the question the message exists to answer: the plist's `UserName`
    decides who the process runs as, and the domain decides who may change the
    job. Reading the first as the second is why the sudo looks unnecessary.
    """
    monkeypatch.setattr(launch_agent.os, "geteuid", lambda: 501)

    with pytest.raises(PermissionError) as failure:
        action(paths)

    message = str(failure.value)
    assert "system domain" in message
    assert "unprivileged account" in message


class _Result:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode


def test_restart_without_root_asks_sudo_for_only_the_kickstart(
    paths, monkeypatch
) -> None:
    """The command sent to sudo must match the narrow sudoers rule exactly.

    The rule allows one `launchctl kickstart -k` per service and nothing else,
    so any other shape would be refused or would need a wider rule.
    """
    paths = replace(paths, installed=paths.rendered)
    paths.installed.parent.mkdir(parents=True)
    paths.installed.write_text("plist")
    monkeypatch.setattr(launch_agent.os, "geteuid", lambda: 501)
    ran: list[list[str]] = []

    def run(command, **_):
        ran.append(command)
        return _Result(0)

    monkeypatch.setattr(launch_agent.subprocess, "run", run)

    launch_agent.restart(paths)

    assert ran[-1] == [
        "/usr/bin/sudo",
        "/bin/launchctl",
        "kickstart",
        "-k",
        "system/local.oris.scheduler",
    ]


def test_restart_without_root_refuses_to_start_a_stopped_service(
    paths, monkeypatch
) -> None:
    """Bootstrapping needs root, and no sudoers rule covers it."""
    paths = replace(paths, installed=paths.rendered)
    paths.installed.parent.mkdir(parents=True)
    paths.installed.write_text("plist")
    monkeypatch.setattr(launch_agent.os, "geteuid", lambda: 501)
    monkeypatch.setattr(launch_agent.subprocess, "run", lambda command, **_: _Result(1))

    with pytest.raises(PermissionError, match="Re-run with sudo"):
        launch_agent.restart(paths)


def test_stop_returns_only_once_launchd_has_let_the_service_go(
    paths, monkeypatch
) -> None:
    """Install loads the service straight after stopping it.

    If stop returned while launchd still held the old service, that load would
    fail, so stop must keep checking until the service is gone.
    """
    monkeypatch.setattr(launch_agent.os, "geteuid", lambda: 0)
    monkeypatch.setattr(launch_agent.time, "sleep", lambda _: None)
    answers = iter([True, True, True, False])
    monkeypatch.setattr(launch_agent, "is_loaded", lambda _: next(answers))
    ran: list[list[str]] = []
    monkeypatch.setattr(
        launch_agent.subprocess, "run", lambda command, **_: ran.append(command)
    )

    launch_agent.stop(paths)

    assert ran == [["/bin/launchctl", "bootout", "system/local.oris.scheduler"]]
    assert next(answers, "drained") == "drained"


def test_the_daemon_is_addressed_in_the_system_domain() -> None:
    """Not `gui/<uid>`, which exists only while its user is logged in."""
    assert domain_target() == "system"
    assert service_target(label_for("scheduler")) == "system/local.oris.scheduler"


def test_managing_a_service_needs_neither_the_checkout_nor_the_account(
    tmp_path: Path,
) -> None:
    """What `restart` reads is fixed, which is why the command takes no arguments.

    The installed plist is named from the label alone and lives in a fixed
    directory, so a restart cannot be told the wrong checkout or the wrong
    service account.
    """
    from_one = LaunchAgentPaths.from_project_root(tmp_path, "scheduler", user="bot")
    from_other = LaunchAgentPaths.from_project_root(
        tmp_path / "elsewhere", "scheduler", user="someone"
    )

    assert from_one.installed == from_other.installed
    assert from_one.installed.parent == LAUNCH_DAEMONS
    assert from_one.label == from_other.label
