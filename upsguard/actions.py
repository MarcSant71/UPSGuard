"""Shutdown actions: run the NAS script and shut Windows down, with a cancellable countdown.

The UPS itself is never turned off: other equipment on it (router, disks) keeps running for as
long as the battery lasts.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import subprocess
import threading
from pathlib import Path
from typing import Callable, Sequence

from .config import Config

log = logging.getLogger(__name__)

# shutdown.exe reason "Unplanned: Power Failure: Environment"
SHUTDOWN_REASON = "u:6:12"


def _system32(exe: str) -> str:
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / exe)


Runner = Callable[..., "subprocess.CompletedProcess[str]"]
Spawner = Callable[..., "subprocess.Popen[str]"]
# Returns why a script must not run, or None. The service passes winsec.script_problem: it runs
# as SYSTEM, so a script that ordinary users can change would give them SYSTEM rights.
ScriptCheck = Callable[[str], "str | None"]


class ShutdownActions:
    def __init__(
        self,
        cfg: Config,
        run: Runner = subprocess.run,
        spawn: Spawner = subprocess.Popen,
        check_script: ScriptCheck | None = None,
    ) -> None:
        self.cfg = cfg
        self._check_script = check_script
        self._run = run
        self._spawn = spawn
        self.nas_script_started = False
        self.windows_shutdown_pending = False

    @property
    def dry_run(self) -> bool:
        return not self.cfg.shutdown.enabled

    def shutdown(self, reason: str) -> list[str]:
        """Start the NAS script, then the Windows countdown. Returns problems worth notifying."""
        problems: list[str] = []
        script = self.cfg.shutdown.nas_script
        if self.dry_run:
            if script:
                log.warning("DRY RUN: would run %s", script)
            log.warning("DRY RUN: would shut Windows down in %ss (%s)", self.cfg.shutdown.warning_seconds, reason)
            return problems
        if script:
            refused = self._check_script(script) if self._check_script else None
            if refused:
                log.error("script NOT run: %s", refused)
                problems.append(f"script not run: {refused}")
            elif self._start_script(script):
                self.nas_script_started = True
            else:
                problems.append(f"could not run {script}")
        if self._schedule_windows_shutdown(reason):
            self.windows_shutdown_pending = True
        else:
            problems.append("Windows refused the shutdown command")
        return problems

    def cancel(self) -> list[str]:
        """AC came back: abort the Windows countdown. Returns notes worth notifying."""
        notes: list[str] = []
        if self.windows_shutdown_pending:
            if self._command([_system32("shutdown.exe"), "/a"]):
                notes.append("Windows shutdown aborted")
            else:
                notes.append("could not abort the Windows shutdown (too late?)")
            self.windows_shutdown_pending = False
        if self.nas_script_started:
            notes.append("the NAS was already told to shut down: turn it on again")
            self.nas_script_started = False
        return notes

    # -- helpers -----------------------------------------------------------------------

    def _start_script(self, script: str) -> bool:
        if not Path(script).is_file():
            log.error("NAS script not found: %s", script)
            return False
        logfile = self.cfg.data_dir / "nas_shutdown.log"
        try:
            out = logfile.open("a", encoding="utf-8")
            out.write(f"\n=== {dt.datetime.now().isoformat(timespec='seconds')} {script}\n")
            out.flush()
            proc = self._spawn(
                [_system32("cmd.exe"), "/c", script],
                stdout=out,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            log.error("could not start %s: %s", script, exc)
            return False
        log.warning("started %s (pid %s), output in %s", script, proc.pid, logfile)
        threading.Thread(target=self._wait_script, args=(proc, out), name="nas-script", daemon=True).start()
        return True

    def _wait_script(self, proc: "subprocess.Popen[str]", out) -> None:  # noqa: ANN001
        try:
            code = proc.wait(timeout=self.cfg.shutdown.nas_timeout)
            log.warning("NAS script finished with code %s", code)
        except subprocess.TimeoutExpired:
            log.error("NAS script still running after %ss: killed", self.cfg.shutdown.nas_timeout)
            proc.kill()
        finally:
            out.close()

    def _schedule_windows_shutdown(self, reason: str) -> bool:
        seconds = self.cfg.shutdown.warning_seconds
        comment = f"UPSGuard: power failure ({reason}). Shutting down in {seconds} s."
        args = [_system32("shutdown.exe"), "/s", "/t", str(seconds), "/d", SHUTDOWN_REASON, "/c", comment]
        if seconds == 0:
            args.insert(2, "/f")  # with /t > 0, /f is already implied
        ok = self._command(args)
        if ok:
            log.warning("Windows shutdown scheduled in %ss", seconds)
        return ok

    def _command(self, args: Sequence[str]) -> bool:
        try:
            result = self._run(
                list(args),
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            log.error("%s failed: %s", args[0], exc)
            return False
        if result.returncode != 0:
            log.error("%s exited %s: %s", Path(args[0]).name, result.returncode, (result.stderr or result.stdout).strip())
            return False
        return True
