"""Render and manage the macOS LaunchDaemons for ORIS services.

Daemons rather than per-user LaunchAgents. A LaunchAgent lives in
`gui/<uid>`, a domain that exists only while that user is logged in, so a
machine that reboots without someone signing in runs nothing. That is why
no scheduled job ran here between 18 and 31 August.

launchd runs a daemon as root unless told otherwise, so `UserName` is
required rather than optional. These services read models and write reports
as an ordinary account, and none of that wants root.
"""

import argparse
import grp
import os
import pwd
import subprocess
import time
from dataclasses import dataclass
from html import escape
from pathlib import Path
from string import Template

from oris.schedules import DEFAULT_SCHEDULE_FILE

LAUNCHCTL = Path("/bin/launchctl")
STOP_TIMEOUT_SECONDS = 30
"""How long to wait for a stopped service to leave launchd.

launchd gives a process 20 seconds to exit after asking it to stop before
killing it, so this covers that with room to spare.
"""
SUDO = Path("/usr/bin/sudo")
PLUTIL = Path("/usr/bin/plutil")
LAUNCH_DAEMONS = Path("/Library/LaunchDaemons")

# Every service is named, launched, and logged the same way: one label built
# from its name, one absolute executable inside the project's own virtual
# environment, one pair of log files named after it. A service that needed its
# own convention would be a service whose paths could drift from the rest.
SERVICES = ("scheduler", "phoenix", "web")
EXECUTABLES = {
    "scheduler": "oris-scheduler",
    "phoenix": "oris-phoenix",
    "web": "oris-web",
}


def default_user() -> str:
    """The account a daemon should run as when none was named.

    Under `sudo`, the invoking account rather than root: someone typing
    `sudo orisctl scheduler install` means their own account, and
    silently installing a root daemon would be the opposite of what
    running unprivileged is for.
    """
    return os.environ.get("SUDO_USER") or pwd.getpwuid(os.getuid()).pw_name


def primary_group(user: str) -> str:
    """The login group of one account, looked up rather than assumed."""
    return grp.getgrgid(pwd.getpwnam(user).pw_gid).gr_name


def label_for(service: str) -> str:
    """Return the launchd label for one ORIS service."""
    return f"local.oris.{service}"


@dataclass(frozen=True)
class LaunchAgentPaths:
    """Resolved project and user paths used by the LaunchAgent."""

    service: str
    label: str
    project_root: Path
    template: Path
    rendered: Path
    installed: Path
    executable: Path
    log_directory: Path
    user: str = ""
    group: str = ""

    @classmethod
    def from_project_root(
        cls,
        project_root: Path,
        service: str = "scheduler",
        *,
        user: str = "",
        group: str = "",
    ) -> "LaunchAgentPaths":
        """Resolve every path for one service from one explicit project root."""
        root = project_root.expanduser().resolve()
        label = label_for(service)
        filename = f"{label}.plist"
        return cls(
            service=service,
            label=label,
            project_root=root,
            template=(root / "launchd" / f"{label}.plist.template"),
            rendered=root / "artifacts" / "launchd" / filename,
            installed=LAUNCH_DAEMONS / filename,
            executable=root / ".venv" / "bin" / EXECUTABLES[service],
            log_directory=root / "logs",
            user=user,
            group=group,
        )


def schedule_file_for(user: str) -> Path:
    """The schedule the scheduler will read when it runs as `user`.

    Checked at install time so a scheduler is never installed that can only
    fail on start. `orisctl` often runs under sudo for another account, so the
    home folder comes from that account, not from whoever is running this.
    """
    home = Path(pwd.getpwnam(user).pw_dir) if user else Path.home()
    return home / DEFAULT_SCHEDULE_FILE.relative_to(Path.home())


def render_plist(paths: LaunchAgentPaths) -> bool:
    """Render a valid machine-specific plist and report whether it changed."""
    if not paths.executable.is_file():
        raise FileNotFoundError(f"Service executable not found: {paths.executable}")
    if paths.service == "scheduler":
        schedule_file = schedule_file_for(paths.user)
        if not schedule_file.is_file():
            raise FileNotFoundError(
                f"Schedule file not found: {schedule_file}. Copy "
                "schedules.example.toml there, as that account, and edit it."
            )

    substitutions = {
        "label": escape(paths.label),
        "executable": escape(str(paths.executable)),
        "project_root": escape(str(paths.project_root)),
        "stdout_path": escape(str(paths.log_directory / f"{paths.service}.stdout.log")),
        "stderr_path": escape(str(paths.log_directory / f"{paths.service}.stderr.log")),
        "user": escape(paths.user),
        "group": escape(paths.group),
    }

    template = Template(paths.template.read_text(encoding="utf-8"))
    content = template.substitute(substitutions)

    if (
        paths.rendered.exists()
        and paths.rendered.read_text(encoding="utf-8") == content
    ):
        return False

    paths.rendered.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = paths.rendered.with_suffix(".plist.tmp")
    try:
        temporary_path.write_text(content, encoding="utf-8")
        temporary_path.replace(paths.rendered)
    finally:
        temporary_path.unlink(missing_ok=True)
    return True


def validate_plist(path: Path) -> None:
    """Use macOS's plist validator before installation."""
    subprocess.run(
        [str(PLUTIL), "-lint", str(path)],
        check=True,
    )


def service_target(label: str) -> str:
    """Return the system-domain launchd target for one service."""
    return f"system/{label}"


def domain_target() -> str:
    """Return the system launchd domain.

    Not `gui/<uid>`: that domain exists only while its user is logged
    in, and a job that needs someone logged in is what this replaces.
    """
    return "system"


def require_root(action: str) -> None:
    """Fail before doing any work when this lacks the privileges to finish.

    Checked up front rather than left to the first write or the first
    `launchctl` call. A plist on disk that launchd never loaded looks exactly
    like a working install until the machine reboots without it, and a
    `launchctl` refusal arrives as a called-process traceback that says
    nothing about needing root.

    Every action that changes the job needs this, not only the two that write
    the plist. Bootstrapping, booting out and kickstarting all address
    launchd's system domain, which belongs to root no matter which
    unprivileged account the service is configured to run as -- a distinction
    the message spells out, because the natural reading of an unprivileged
    service is that managing it should be unprivileged too.
    """
    if os.geteuid() != 0:
        raise PermissionError(
            f"{action} needs root. The daemon is installed in {LAUNCH_DAEMONS} and "
            "loads into launchd's system domain, which only root may change -- "
            "regardless of the unprivileged account the service itself runs as. "
            "Re-run with sudo."
        )


def require_user(paths: "LaunchAgentPaths") -> None:
    """Refuse to install a daemon that would run as root."""
    if not paths.user:
        raise ValueError(
            "A daemon needs a user to run as, or launchd runs it as root. Pass --user."
        )


def is_loaded(label: str) -> bool:
    """Return whether launchd currently knows this service."""
    result = subprocess.run(
        [str(LAUNCHCTL), "print", service_target(label)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def service_state(paths: LaunchAgentPaths) -> str:
    """Say whether a service is running, stopped, or was never installed.

    Stopped and never installed are kept apart because the cure differs: one
    starts, the other has to be installed first. Reading this needs no root.
    """
    if not paths.installed.is_file():
        return "not installed"
    return "running" if is_loaded(paths.label) else "stopped"


def start(paths: LaunchAgentPaths) -> None:
    """Load an installed LaunchAgent if it is not already running."""
    require_root("Starting a LaunchDaemon")
    if not paths.installed.is_file():
        raise FileNotFoundError(f"LaunchAgent is not installed: {paths.installed}")
    if not is_loaded(paths.label):
        subprocess.run(
            [str(LAUNCHCTL), "bootstrap", domain_target(), str(paths.installed)],
            check=True,
        )


def stop(paths: LaunchAgentPaths) -> None:
    """Unload the service, and return only once launchd has let it go.

    `launchctl bootout` can return while the old process is still exiting.
    Loading the service again in that window fails with "Bootstrap failed: 5:
    Input/output error", which is what a reinstall over a running scheduler
    did on the mini on 2026-12-22.
    """
    require_root("Stopping a LaunchDaemon")
    if not is_loaded(paths.label):
        return
    subprocess.run(
        [str(LAUNCHCTL), "bootout", service_target(paths.label)],
        check=True,
    )
    deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
    while is_loaded(paths.label):
        if time.monotonic() > deadline:
            raise TimeoutError(
                f"{paths.label} was still loaded {STOP_TIMEOUT_SECONDS}s after "
                "being stopped."
            )
        time.sleep(0.5)


def install(paths: LaunchAgentPaths) -> None:
    """Render, install, and bootstrap the system LaunchDaemon."""
    require_user(paths)
    require_root("Installing a LaunchDaemon")
    render_plist(paths)
    validate_plist(paths.rendered)

    stop(paths)

    paths.installed.parent.mkdir(parents=True, exist_ok=True)
    paths.log_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary_path = paths.installed.with_suffix(".plist.tmp")
    try:
        temporary_path.write_bytes(paths.rendered.read_bytes())
        temporary_path.chmod(0o644)
        temporary_path.replace(paths.installed)
    finally:
        temporary_path.unlink(missing_ok=True)

    subprocess.run(
        [str(LAUNCHCTL), "bootstrap", domain_target(), str(paths.installed)],
        check=True,
    )


def uninstall(paths: LaunchAgentPaths) -> None:
    """Boot out and remove only this daemon's installed plist."""
    require_root("Uninstalling a LaunchDaemon")
    stop(paths)
    paths.installed.unlink(missing_ok=True)


def restart(paths: LaunchAgentPaths) -> None:
    """Start an installed service or restart the loaded service.

    Without root, a running service is restarted through `sudo` with exactly
    the `launchctl kickstart -k` command a narrow sudoers rule can allow, so
    the service account can restart it with no password and no wider rights.
    Anyone else is asked for their password by sudo. Starting a stopped
    service still needs root, because no such rule covers it.
    """
    if not paths.installed.is_file():
        raise FileNotFoundError(f"LaunchAgent is not installed: {paths.installed}")
    kickstart = [str(LAUNCHCTL), "kickstart", "-k", service_target(paths.label)]
    if os.geteuid() != 0:
        if not is_loaded(paths.label):
            require_root("Starting a stopped LaunchDaemon")
        subprocess.run([str(SUDO), *kickstart], check=True)
        return
    if is_loaded(paths.label):
        subprocess.run(kickstart, check=True)
    else:
        subprocess.run(
            [str(LAUNCHCTL), "bootstrap", domain_target(), str(paths.installed)],
            check=True,
        )


def status(paths: LaunchAgentPaths) -> int:
    """Print launchd's service status and return a shell-compatible code."""
    if not paths.installed.is_file():
        print(f"Not installed: {paths.installed}")
        return 1
    if not is_loaded(paths.label):
        print(f"Installed but not loaded: {paths.installed}")
        return 1
    return subprocess.run(
        [str(LAUNCHCTL), "print", service_target(paths.label)],
        check=False,
    ).returncode


def main() -> None:
    """Manage ORIS services."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument(
        "service",
        choices=SERVICES,
        help="service to manage",
    )
    parser.add_argument(
        "action",
        choices=(
            "render",
            "install",
            "uninstall",
            "start",
            "stop",
            "restart",
            "status",
        ),
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
        help="ORIS project root (default: current directory)",
    )
    parser.add_argument(
        "--user",
        default=None,
        help="account the daemon runs as (default: the invoking account)",
    )
    parser.add_argument(
        "--group",
        default=None,
        help="group the daemon runs as (default: that user's login group)",
    )
    args = parser.parse_args()
    user = args.user or default_user()
    try:
        group = args.group or primary_group(user)
    except KeyError:
        raise SystemExit(f"No such account: {user}") from None
    paths = LaunchAgentPaths.from_project_root(
        args.project_root, args.service, user=user, group=group
    )

    if args.action == "render":
        changed = render_plist(paths)
        validate_plist(paths.rendered)
        state = "Rendered" if changed else "Already current"
        print(f"{state}: {paths.rendered}")
    elif args.action == "install":
        install(paths)
        print(f"Installed and loaded: {paths.installed}")
    elif args.action == "uninstall":
        uninstall(paths)
        print(f"Uninstalled: {paths.installed}")
    elif args.action == "start":
        start(paths)
        print(f"Started: {paths.label}")
    elif args.action == "stop":
        stop(paths)
        print(f"Stopped: {paths.label}")
    elif args.action == "restart":
        restart(paths)
        print(f"Restarted: {paths.label}")
    else:
        raise SystemExit(status(paths))
