"""The exam engine: one UI-agnostic service used by the TUI and the CLI (and,
later, the browser UI). Every operation is safe to call again after a crash."""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import box, config, labfacts, labspec, ledger, log, paths, proc, remote, secrets_util
from . import session as S
from .bank import Bank, load_bank, render
from .bank.select import SelectedTask, generate, practice, seen_factors
from .config import Settings
from .grader import Grader, archive_grading, gradings, objective_recency, previous_exams, write_report
from .lab import Lab, LabError

_log = log.get("engine")
StepFn = Callable[[str], None]
LineFn = Callable[[str], None]

BASELINE = "baseline"
EXAM_START = "exam-start"
PRE_SUBMIT = "pre-submit"            # the lab as it was submitted, memory included: "Continue the exam"
SETUP_REPO = "/etc/yum.repos.d/zz-autorelabel-setup.repo"
CONSOLE_HOOK = "/etc/profile.d/autorelabel-console.sh"
# A serial console has no way to tell the guest how big the window showing it is, so the shell
# assumes 80 columns, and a longer command line wraps back over the prompt. At each login on the
# console this asks the terminal itself (move the cursor far down and right, ask where it is) and
# sets the size. Inert anywhere else: SSH logins, scripts, the grader. The Exam Desk also sets the
# size whenever its window changes (Engine.size_console).
CONSOLE_HOOK_SH = r"""# autorelabel: let a login on the serial console know the size of the window showing it.
if [ -n "$BASH_VERSION" ] && [ -t 0 ] && [ -t 1 ]; then
    case "$(tty)" in
    /dev/ttyS*)
        __ar_tty=$(stty -g)
        stty -echo -icanon min 0 time 10
        printf '\0337\033[9999;9999H\033[6n\0338'
        IFS='[;' read -r -d R -t 1 __ar_esc __ar_rows __ar_cols
        stty "$__ar_tty"
        case "$__ar_rows:$__ar_cols" in
        *[!0-9:]* | :* | *:) ;;
        *) stty rows "$__ar_rows" cols "$__ar_cols" ;;
        esac
        unset __ar_tty __ar_esc __ar_rows __ar_cols
        ;;
    esac
fi
"""
CODE_SERVER_LOCAL_PORT = 18080        # first port tried for the code-server tunnel on this host


def starting_point(sess: S.Session) -> str:
    """What a session's starting point is made of: its exam, tasks with their parameters, and
    root passwords. A retake copies all of them, so it matches the session it retakes."""
    data = json.dumps([sess.exam, sess.tasks, sess.passwords], sort_keys=True, default=str)
    return hashlib.sha256(data.encode()).hexdigest()[:16]


class EngineError(RuntimeError):
    """`user_fixable`: the user's situation, not a failure (no problem report is written)."""

    def __init__(self, message: str, hint: str = "", user_fixable: bool = False):
        super().__init__(message)
        self.hint = hint
        self.user_fixable = user_fixable


def fresh_checkpoint(directory: Path) -> Path:
    """A new checkpoint file for an unofficial grading. Numbered, not timestamped: self-test
    rounds can start within the same second, and reusing a finished checkpoint would return the
    previous round's results."""
    n = 1
    while (directory / f"check-{n:03d}.json").exists():
        n += 1
    return directory / f"check-{n:03d}.json"


def bank_digest(exam: str) -> str:
    h = hashlib.sha256()
    for p in sorted((paths.BANKS / exam).rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(paths.BANKS)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:12]


class Engine:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or config.load()

    # --- helpers ----------------------------------------------------------------------------
    def bank(self, exam: str) -> Bank:
        return load_bank(exam)

    def lab(self, exam: str) -> Lab:
        return Lab(self.settings, exam)

    # --- lab VMs on quit ----------------------------------------------------------------------
    def running_labs(self) -> dict[str, list[str]]:
        """exam -> its VMs that are up (not shut off), for every lab that has any."""
        if not self.settings.configured:
            return {}
        out = {}
        for exam in labspec.EXAMS:
            try:
                names = self.lab(exam).running()
            except Exception as exc:          # a broken hypervisor must not stop autorelabel from quitting
                _log.warning("could not read the %s lab's power state: %s", exam, exc)
                continue
            if names:
                out[exam] = names
        return out

    # the states in which the lab's VMs must stay up: a lab being prepared, an exam whose clock runs
    # (paused ones too: they wake up where they were), one locked or being graded (the submission is
    # saved with the VMs' memory before grading). A prepared exam doesn't need them: starting it
    # brings them up first (see start); nor does a graded, abandoned or interrupted one.
    LAB_BUSY_STATES = frozenset({S.PROVISIONING, S.IN_PROGRESS, S.LOCKED, S.GRADING, S.GRADING_INTERRUPTED})

    @classmethod
    def lab_in_use(cls, sess: S.Session | None) -> bool:
        """True while the current session needs its VMs running (see LAB_BUSY_STATES)."""
        return sess is not None and sess.state in cls.LAB_BUSY_STATES

    # --- changing the hypervisor ----------------------------------------------------------------
    SWITCH_BLOCKED = frozenset({S.PROVISIONING, S.IN_PROGRESS, S.INTERRUPTED, S.LOCKED, S.GRADING,
                                S.GRADING_INTERRUPTED})

    def provider_switch_problem(self, target: str) -> str:
        """Why the hypervisor can't be changed to `target` now, or "" if it can. A prepared exam
        doesn't stop it (it is abandoned: its lab is the other hypervisor's)."""
        from . import doctor

        if target not in config.PROVIDERS:
            return f"unknown hypervisor {target!r}"
        if target == self.settings.provider:
            return ""
        sess = S.current()
        if sess and sess.state in self.SWITCH_BLOCKED:
            what = {S.PROVISIONING: "is being prepared", S.LOCKED: "is being graded", S.GRADING: "is being graded",
                    S.GRADING_INTERRUPTED: "still has to be graded"}.get(sess.state, "is in progress")
            return f"Your {sess.exam.upper()} {sess.mode} {what}. Finish it first: its lab runs on {sess.provider}."
        return doctor.provider_problem(target)

    def switch_provider(self, target: str, on_step: StepFn | None = None) -> list[str]:
        """Change the hypervisor: a prepared exam is abandoned, the current hypervisor's lab VMs are
        shut down (never both hypervisors' VMs at once; their disks stay), then the setting is saved.
        The next exam builds the new hypervisor's box if needed, then its lab. Returns what was done."""
        why = self.provider_switch_problem(target)
        if why:
            raise EngineError(why, user_fixable=True)
        done = []
        sess = S.current()
        if sess and sess.state not in (S.GRADED, S.ABANDONED):
            self.abandon(sess)
            done.append(f"abandoned the prepared {sess.exam.upper()} {sess.mode}")
        if self.running_labs():
            forced = self.shutdown_labs(on_step)
            done.append("shut down the lab VMs" + (f" (powered off: {', '.join(forced)})" if forced else ""))
        st = config.load()
        st.provider = target
        config.save(st)
        self.settings = st
        _log.info("hypervisor changed to %s", target)
        return done

    def shutdown_labs(self, on_step: StepFn | None = None) -> list[str]:
        """Shut down the VMs of every lab (disks, snapshots and results stay). Only when no
        session needs them: see lab_in_use. Returns the VMs that had to be powered off."""
        forced = []
        for exam in self.running_labs():
            if on_step:
                on_step(f"Shutting down the {exam.upper()} lab VMs")
            forced += [f"{exam}-{n}" for n in self.lab(exam).shutdown_all()]
        return forced

    def _setup_lib(self) -> str:
        return (paths.BANKS / "lib" / "setup-lib.sh").read_text()

    # --- session creation -------------------------------------------------------------------
    def create(self, exam: str, *, mode: str = "exam", seed: int | None = None,
               task_ids: list[str] | None = None, timed: bool = True, sweep: int | None = None) -> S.Session:
        if not self.settings.configured:
            raise EngineError("setup is not complete", "Run ./autorelabel to finish the setup wizard.",
                              user_fixable=True)
        bank = self.bank(exam)
        seed = seed if seed is not None else random.SystemRandom().randrange(1, 10**9)
        if mode == "exam":
            selected = generate(bank, seed, objective_recency(exam), seen_factors(previous_exams(exam)))
        else:
            if not task_ids:
                raise EngineError("no tasks chosen for practice", user_fixable=True)
            selected = practice(bank, task_ids, seed, sweep=sweep)
        sess = S.Session(id=S.new_id(), exam=exam, mode=mode, seed=seed, created=time.time(),
                         profile=self.settings.profile, provider=self.settings.provider,
                         scoring=self.settings.scoring,
                         duration_s=(bank.blueprint.duration_minutes * 60) if (mode == "exam" or timed) else 0,
                         tasks=[s.to_json() for s in selected],
                         forgive_downtime=self.settings.forgive_downtime,
                         show_difficulty=self.settings.show_difficulty_during_exam or mode == "practice",
                         warnings_minutes=list(self.settings.warnings_minutes),
                         bank_digest=bank_digest(exam),
                         box=box.manifest(self.settings, self.settings.provider) or {})
        lab = self.lab(exam)
        # A task in the exclusive group "<node>-root-password" (resetting it) keeps it unknown.
        owned = {g for t in sess.tasks for g in bank.tasks[t["task"]].exclusive}
        own = self.settings.root_password if not config.root_password_problem(self.settings.root_password) else ""
        sess.own_password = bool(own)
        for name in lab.names():
            if lab.vm(name).spec.role == "utility":
                sess.passwords[name] = secrets_util.password()
                continue
            pw = own or secrets_util.password()
            sess.passwords[name] = pw
            if f"{name}-root-password" not in owned:
                sess.given[name] = pw
        sess.broken_nodes = sorted({bank.tasks[t["task"]].node for t in sess.tasks
                                    if bank.tasks[t["task"]].breaks_boot})
        sess.save()
        sess.event("created", seed=seed, tasks=[t["task"] for t in sess.tasks])
        S.set_current(sess)
        return sess

    # --- preparing the lab for a session -------------------------------------------------------
    def prepare(self, sess: S.Session, *, on_step: StepFn | None = None, on_line: LineFn | None = None,
                cancel: threading.Event | None = None) -> None:
        step = on_step or (lambda s: None)
        bank = self.bank(sess.exam)
        lab = self.lab(sess.exam)
        sess.transition(S.PROVISIONING)
        self._drop_submission(lab, sess.exam)  # a new starting point: an older exam can't be carried on
        try:
            self._ensure_baseline(lab, step, on_line, cancel, keep=sess.id)
            step("Restoring a clean lab")
            lab.revert(BASELINE)
            lab.start_all()
            missing = lab.wait_all(timeout=600)
            if missing:
                raise EngineError(f"{', '.join(missing)} did not start", "Try again; if it persists: Lab → Rebuild.")
            step("Preparing this exam's starting point")
            self._apply_setups(sess, bank, lab, step, on_line)
            step("Saving the exam starting point (for Reset node / Retake)")
            lab.snapshot_all(EXAM_START, f"session {sess.id}")
            lab.save_state(exam_start=starting_point(sess))
            lab.start_all()
            healthy = [n for n in lab.names() if n not in sess.broken_nodes]
            missing = lab.wait_all(healthy, timeout=600)
            if missing:
                raise EngineError(f"{', '.join(missing)} did not start after setup")
        except (LabError, EngineError, remote.SSHConfigError) as exc:
            sess.transition(S.PROVISION_FAILED, error=str(exc))
            raise
        except Exception as exc:  # unexpected: keep the session recoverable
            _log.exception("prepare failed")
            sess.transition(S.PROVISION_FAILED, error=repr(exc))
            raise
        sess.transition(S.READY)

    def _ensure_baseline(self, lab: Lab, step: StepFn, line: LineFn | None, cancel: threading.Event | None,
                         *, keep: str) -> None:
        st = lab.state()
        other = "rhce" if lab.exam == "rhcsa" else "rhcsa"
        other_lab = self.lab(other)
        if other_lab.exists():
            step(f"Removing the {other.upper()} lab (only one lab at a time)")
            self.destroy_lab(other)
        fresh = (not lab.exists() or st.get("phase") not in ("baseline", "ready")
                 or st.get("profile") != self.settings.profile
                 or st.get("provider", lab.provider) != lab.provider     # lab.json describes the other hypervisor's lab
                 or not all(BASELINE in lab.hv.snapshots(v.domain) for v in lab.vms))
        if fresh:
            if lab.exists():
                step("Rebuilding the lab")
                self.end_sessions_on_lab(lab.exam, keep=keep)
                lab.destroy()
            lab.up(root_passwords={n: secrets_util.password() for n in lab.names()}, on_step=step,
                   on_line=line, cancel=cancel)
            step("Saving the clean lab (baseline snapshot)")
            lab.snapshot_all(BASELINE, "clean provisioned lab")
            lab.save_state(phase="baseline", exam_start=None)

    def _apply_setups(self, sess: S.Session, bank: Bank, lab: Lab, step: StepFn, line: LineFn | None) -> None:
        facts = lab.facts()
        lib = self._setup_lib()
        # By IP address: a task may break name resolution (DNS drills) before a later setup,
        # or a practice drill, needs packages.
        base = f"http://{facts['utility']['ip']}/rhel10"
        repo = (f"[setup-BaseOS]\nname=setup\nbaseurl={base}/BaseOS\ngpgcheck=1\n"
                f"gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\n"
                f"[setup-AppStream]\nname=setup\nbaseurl={base}/AppStream\ngpgcheck=1\n"
                f"gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\n")
        exam_nodes = [v.name for v in lab.vms if v.spec.role != "utility"]
        if sess.exam == "rhce":
            sess.accounts = lab.accounts()
            sess.save()
        # Prelude: passwords, the Red Hat signing keys, the console size hook, temporary setup
        # repository (the RHCE control node keeps the lab.repo it was built with). No login banner:
        # the exam's rules say to leave mgmt0 and the grading account alone, as the real exam's do.
        # The keys are imported with rpm because dnf's own key parsing (libdnf keysFromFd on
        # RHEL 10.0) intermittently fails with "Parsing armored OpenPGP packet(s) failed", which
        # broke setups and would break a candidate's first `dnf install` the same way.
        for n in exam_nodes:
            script = (
                f"echo 'root:{sess.passwords[n]}' | chpasswd\n"
                "rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\n"
                f"cat > {CONSOLE_HOOK} <<'EOF'\n{CONSOLE_HOOK_SH}EOF\n"
            )
            if lab.vm(n).spec.role != "control":
                script += f"cat > {SETUP_REPO} <<'EOF'\n{repo}EOF\n"
            res = remote.run_script(lab.target(n), script, timeout=60)
            if not res.ok:
                raise EngineError(f"could not prepare {n}: {res.tail(3)}")
        # Task setups: regular tasks first, anchors last (the network anchor removes connectivity).
        entries = sorted(sess.tasks, key=lambda e: (bool(bank.tasks[e["task"]].anchor), e["number"]))
        for e in entries:
            task = bank.tasks[e["task"]]
            for node, script in [(n, sc) for target, sc in task.setup_scripts.items()
                                 for n in labfacts.script_nodes(target, facts)]:
                step(f"Task {e['number']}: preparing {node}")
                env = {**render.env_for(e["params"], facts), "AR_NODE": node, "AR_TASK": task.id}
                res = remote.run_script(lab.target(node), lib + "\n" + script.read_text(), env=env, timeout=900)
                if line:
                    for out_line in (res.out + res.err).splitlines():
                        line(f"[{node}] {out_line}")
                if not res.ok:
                    raise EngineError(f"setup of task {e['number']} ({task.id}) failed on {node}", res.tail(5))
        # Practice: prerequisites the drill doesn't include are solved for you (RHCE: Ansible
        # configuration and SSH access), so one task can be practised on its own.
        if sess.mode != "exam":
            present = {bank.tasks[e["task"]].anchor for e in sess.tasks}
            for anchor in bank.blueprint.practice_prereqs:
                task = next((t for t in bank.tasks.values() if t.anchor == anchor), None)
                if anchor in present or task is None:
                    continue
                step(f"Setting up the prerequisite: {task.title}")
                params = practice(bank, [task.id], sess.seed)[0].params
                for node, script in [(n, sc) for target, sc in task.solution_scripts.items()
                                     for n in labfacts.script_nodes(target, facts)]:
                    env = {**render.env_for(params, facts), "AR_NODE": node, "AR_TASK": task.id,
                           **{f"AR_{u.upper()}_PASSWORD": pw for u, pw in sess.accounts.items()}}
                    res = remote.run_script(lab.target(node), lib + "\n" + script.read_text(), env=env,
                                            timeout=900)
                    if not res.ok:
                        raise EngineError(f"prerequisite {task.id} failed on {node}", res.tail(5))
        # Exams always include the "configure repositories" anchor, so nodes start without any.
        # Practice sessions that don't include it keep working repositories, so a single-task
        # drill is never blocked by an unrelated objective.
        has_repo_anchor = any(bank.tasks[e["task"]].anchor == "repos" for e in sess.tasks)
        for n in exam_nodes:
            if lab.vm(n).spec.role == "control":
                continue
            if has_repo_anchor or sess.mode == "exam":
                cmd = f"rm -f {SETUP_REPO}"
            else:
                cmd = (f"sed 's/^\\[setup-/[/; s/^name=setup/name=lab/' {SETUP_REPO} "
                       f"> /etc/yum.repos.d/lab.repo; rm -f {SETUP_REPO}")
            remote.run_script(lab.target(n), cmd + "; dnf clean all >/dev/null 2>&1 || true\n", timeout=60)

    # --- the exam itself -----------------------------------------------------------------------
    def stopped_vms(self, sess: S.Session) -> list[str]:
        """The lab VMs of `sess` that are not running (shut down on quit, or after a host restart)."""
        lab = self.lab(sess.exam)
        up = set(lab.running())
        return [n for n in lab.names() if n not in up]

    def start(self, sess: S.Session, on_step: StepFn | None = None) -> None:
        if sess.state != S.READY:
            raise EngineError(f"cannot start from state {sess.state}", user_fixable=True)
        if self.stopped_vms(sess):
            # before the clock: the boot is not exam time
            (on_step or (lambda s: None))("Starting the lab VMs")
            lab = self.lab(sess.exam)
            lab.prepare_host()
            lab.start_all()
            missing = lab.wait_all([n for n in lab.names() if n not in sess.broken_nodes], timeout=600)
            if missing:
                raise EngineError(f"{', '.join(missing)} did not start", "Try again; if it persists: Lab → Rebuild.")
        sess.started = time.time()
        sess.transition(S.IN_PROGRESS)
        sess.tick()
        if sess.duration_s:
            self.launch_proctor(sess)

    def launch_proctor(self, sess: S.Session) -> None:
        unit = f"autorelabel-proctor-{sess.id}"
        python = sys.executable
        # systemd-run gives the proctor only these: without the workspace it would look for the
        # session in the default one, find nothing and exit, and the clock would stop
        envs = {"PYTHONPATH": str(paths.ROOT / "src"), "AUTORELABEL_ROOT": str(paths.ROOT),
                "AUTORELABEL_WORKSPACE": str(paths.WORKSPACE), "PYTHONPYCACHEPREFIX": str(paths.WORKSPACE / "pycache")}
        if shutil.which("systemd-run") and self._systemd_user_ok():
            ledger.record("systemd-unit", unit, "proctor (transient)", storage_dir=self.settings.storage_dir)
            cmd = ["systemd-run", "--user", "--quiet", "--collect", f"--unit={unit}",
                   f"--working-directory={paths.ROOT}"]
            cmd += [f"--setenv={k}={v}" for k, v in envs.items()]
            cmd += [python, "-m", "autorelabel", "proctor", sess.id]
            res = proc.run(cmd, timeout=30)
            if res.ok:
                sess.event("proctor_started", how="systemd-run", unit=unit)
                return
            _log.warning("systemd-run failed (%s); falling back to a detached process", res.tail(2))
        import subprocess

        logf = open(paths.LOGS / f"proctor-{sess.id}.log", "a")
        subprocess.Popen([python, "-m", "autorelabel", "proctor", sess.id], cwd=paths.ROOT,
                         env={**os.environ, **envs}, stdin=subprocess.DEVNULL, stdout=logf, stderr=logf,
                         start_new_session=True)
        sess.event("proctor_started", how="detached")

    @staticmethod
    def _systemd_user_ok() -> bool:
        res = proc.run(["systemctl", "--user", "is-system-running"], timeout=10)
        return res.out.strip() in ("running", "degraded")

    def proctor_alive(self, sess: S.Session) -> bool:
        hb = sess.heartbeat()
        return bool(hb) and hb.get("boot_id") == S.boot_id() and time.time() - float(hb.get("wall", 0)) < 30

    def can_pause(self, sess: S.Session) -> str:
        """Why `sess` cannot be paused now, or "" if it can."""
        if sess.state != S.IN_PROGRESS:
            return "Only an exam in progress can be paused."
        if not sess.duration_s:
            return "This session has no clock to pause."
        if sess.paused:
            return "The exam is already paused."
        return ""

    def pause(self, sess: S.Session) -> None:
        """Stop the clock and suspend the lab's VMs, so no work can be done while the time stands
        still. The proctor keeps running (it skips warnings, health checks and the lock)."""
        why = self.can_pause(sess)
        if why:
            raise EngineError(why, user_fixable=True)
        sess.pause_clock()
        sess.save()
        self.lab(sess.exam).pause_all()

    def unpause(self, sess: S.Session) -> None:
        """Resume the lab's VMs, then the clock: the time it takes the VMs to wake up is not
        counted."""
        if not sess.paused:
            return
        if sess.state != S.IN_PROGRESS:
            raise EngineError(f"cannot resume an exam that is {sess.state}", user_fixable=True)
        self.lab(sess.exam).resume_all()
        sess.resume_clock()
        sess.save()
        if sess.duration_s and not self.proctor_alive(sess):
            self.launch_proctor(sess)

    def _not_paused(self, sess: S.Session) -> None:
        if sess.paused:
            raise EngineError("The exam is paused. Resume it first.", user_fixable=True)

    def lock(self, sess: S.Session, reason: str = "time") -> None:
        if sess.state not in (S.IN_PROGRESS, S.INTERRUPTED):
            return
        sess.resume_clock()           # submitting a paused exam: the pause ends at the lock
        sess.ended = time.time()
        sess.transition(S.LOCKED, reason=reason)
        self.close_code_server(sess)
        lab = self.lab(sess.exam)
        lab.pause_all()

    def grade(self, sess: S.Session, on_event: Callable[[str, dict[str, Any]], None] | None = None,
              *, official: bool = True, reboot: bool = True) -> dict[str, Any]:
        bank = self.bank(sess.exam)
        lab = self.lab(sess.exam)
        if official and sess.state == S.LOCKED:
            if on_event:
                on_event("phase", {"phase": "save", "label": "Saving the lab as you submitted it (to continue later)"})
            self._save_submission(sess, lab)
        if official:
            if sess.state == S.LOCKED or sess.state == S.GRADING_INTERRUPTED:
                sess.transition(S.GRADING)
            elif sess.state != S.GRADING:
                raise EngineError(f"cannot grade from state {sess.state}", user_fixable=True)
        try:
            g = Grader(sess, lab, bank, on_event)
            if not official:
                g.checkpoint_file = fresh_checkpoint(sess.dir)
            results = g.grade(reboot=reboot)
        except Exception:
            if official:
                sess.transition(S.GRADING_INTERRUPTED)
            raise
        if official:
            results["grading"] = max((g["number"] for g in gradings(sess)), default=0) + 1
            write_report(sess, bank, results)
            sess.transition(S.GRADED, score=results["scaled_score"], passed=results["passed"])
        return results

    def submit(self, sess: S.Session) -> None:
        """End the exam early: lock now; the proctor (or caller) grades."""
        self.lock(sess, reason="submitted")

    def abandon(self, sess: S.Session) -> None:
        self.close_code_server(sess)
        if sess.state != S.ABANDONED:
            sess.transition(S.ABANDONED)
        S.set_current(None)

    def end_sessions_on_lab(self, exam: str, *, keep: str | None = None) -> list[str]:
        """Abandon the sessions that still need `exam`'s lab, which is about to be removed. An exam
        in progress would otherwise keep its clock running in the proctor, with desktop warnings and
        a lock at zero, for VMs that no longer exist. Graded sessions keep their results (a retake
        prepares the lab again). `keep` is the session being prepared on the new lab."""
        current = S.current()          # read first: an abandoned session is no longer "current"
        ended = []
        for s in S.all_sessions():
            if s.exam == exam and s.id != keep and s.state in S.ACTIVE_STATES - {S.GRADING}:
                self.close_code_server(s)
                s.transition(S.ABANDONED, reason="lab removed")
                ended.append(s.id)
        if current and current.id in ended:
            S.set_current(None)
        return ended

    def destroy_lab(self, exam: str, *, on_line: LineFn | None = None) -> list[str]:
        """Remove `exam`'s lab VMs and end the sessions that needed them. Returns their ids."""
        ended = self.end_sessions_on_lab(exam)
        self.lab(exam).destroy(on_line=on_line)
        return ended

    def retake(self, sess: S.Session, *, on_step: StepFn | None = None, on_line: LineFn | None = None,
               cancel: threading.Event | None = None) -> S.Session:
        """Same tasks, same parameters, back to the exam starting point.

        The lab keeps one starting point: the last session prepared on it. When that was another
        session (a practice since, the other exam's lab in between) or the lab was rebuilt, the
        snapshot would start this retake from someone else's tasks, so it is prepared again."""
        lab = self.lab(sess.exam)
        self._drop_submission(lab, sess.exam)  # the retake starts over: the submitted exam is done with
        new = S.Session(**{**{k: getattr(sess, k) for k in S.Session.__dataclass_fields__},
                           "id": S.new_id(), "created": time.time(), "state": S.NEW, "marks": {},
                           "started": None, "ended": None, "incidents": [], "code_port": 0,
                           "paused_at": None, "paused_s": 0.0})
        new.save()
        new.event("retake_of", session=sess.id)
        if not self._holds_starting_point(lab, sess):
            S.set_current(new)                 # a failed preparation can be retried from the home screen
            self.prepare(new, on_step=on_step, on_line=on_line, cancel=cancel)
            return S.load(new.id)
        new.transition(S.PROVISIONING)
        lab.revert(EXAM_START)
        lab.start_all()
        lab.wait_all([n for n in lab.names() if n not in new.broken_nodes], timeout=600)
        new.transition(S.READY)
        S.set_current(new)
        return new

    @staticmethod
    def _holds_starting_point(lab: Lab, sess: S.Session) -> bool:
        if lab.state().get("exam_start") != starting_point(sess) or not lab.exists():
            return False
        return all(EXAM_START in lab.hv.snapshots(v.domain) for v in lab.vms)

    # --- carrying on a submitted exam ------------------------------------------------------------
    @staticmethod
    def _submission_key(exam: str) -> str:
        return f"pre_submit_{exam}"

    def _save_submission(self, sess: S.Session, lab: Lab) -> None:
        """Keep the lab exactly as it was submitted (the VMs are suspended at the lock, so their
        memory is saved too) for "Continue the exam". Grading goes on without it if it fails."""
        lab.save_state(**{self._submission_key(sess.exam): ""})
        try:
            lab.snapshot_live(PRE_SUBMIT, f"session {sess.id} as submitted")
        except Exception as exc:          # never in the way of the grade
            _log.warning("could not save the submitted lab: %s", exc)
            sess.event("submission_not_saved", error=str(exc)[:300])
            return
        lab.save_state(**{self._submission_key(sess.exam): sess.id})
        sess.event("submission_saved")

    def _drop_submission(self, lab: Lab, exam: str) -> None:
        """Forget the submitted exam kept on this lab, and free the disk space its memory took."""
        lab.save_state(**{self._submission_key(exam): ""})
        try:
            for v in lab.vms:
                if PRE_SUBMIT in lab.hv.snapshots(v.domain):
                    lab.hv.snapshot_delete(v.domain, PRE_SUBMIT)
        except Exception as exc:          # only space is lost
            _log.warning("could not delete the submitted-lab snapshot: %s", exc)

    def can_continue(self, sess: S.Session) -> str:
        """Why the graded `sess` can't be carried on from where it was submitted, or "" if it can."""
        if sess.state != S.GRADED:
            return "Only a graded exam can be continued."
        if sess.duration_s and sess.remaining() <= 0:
            return "No time was left when this exam ended."
        current = S.current()
        if current and current.id != sess.id and current.exam == sess.exam and current.state in S.ACTIVE_STATES:
            return "Another session is using this lab. Finish or abandon it first."
        lab = self.lab(sess.exam)
        if lab.state().get(self._submission_key(sess.exam)) != sess.id or not lab.exists() \
                or not all(PRE_SUBMIT in lab.hv.snapshots(v.domain) for v in lab.vms):
            return ("The lab no longer holds this exam as you submitted it: another exam, a practice or a "
                    "retake was prepared on it since.")
        return ""

    def continue_exam(self, sess: S.Session, *, on_step: StepFn | None = None) -> S.Session:
        """GRADED -> IN_PROGRESS: put the lab back exactly as it was submitted (running programs,
        open files and all) and run the clock again with the time that was left. The grading
        stays in the session's grading history; submitting again grades it again."""
        step = on_step or (lambda s: None)
        why = self.can_continue(sess)
        if why:
            raise EngineError(why, user_fixable=True)
        lab = self.lab(sess.exam)
        number = archive_grading(sess)
        sess.event("continued", after_grading=number)
        step("Restoring the lab as you submitted it")
        lab.prepare_host()
        lab.revert(PRE_SUBMIT)
        lab.resume_all()                  # back to suspended, as at the lock: wake up, set the clocks
        lab.start_all()                   # VirtualBox brings a saved state back by starting the VM
        step("Waiting for the nodes")
        missing = lab.wait_all([n for n in lab.names() if n not in sess.broken_nodes], timeout=600)
        if missing:
            _log.warning("after continuing, not reachable yet: %s", ", ".join(missing))
        # the clock: the time since the lock (grading, the results screen) is not counted
        sess.paused_at, sess.ended = sess.ended or time.time(), None
        sess.resume_clock()
        sess.transition(S.IN_PROGRESS, reason="continued", grading=number)
        S.set_current(sess)
        if sess.duration_s:
            self.launch_proctor(sess)
        return S.load(sess.id)

    # --- recovery after crashes / reboots -------------------------------------------------------
    def recover(self, sess: S.Session) -> str:
        """Bring a session back to a consistent state when the app starts. Returns a
        short description of what was done (or "")."""
        if sess.state == S.IN_PROGRESS:
            hb = sess.heartbeat()
            if hb and hb.get("boot_id") != S.boot_id():
                sess.transition(S.INTERRUPTED, why="host rebooted")
                return "The host restarted during your exam. Downtime is not counted. Resume when ready."
            if sess.duration_s and sess.remaining() <= 0:
                self.lock(sess, reason="time")
                return "Time ran out while autorelabel was closed. Your exam has been locked for grading."
            if sess.duration_s and not self.proctor_alive(sess):
                self.launch_proctor(sess)
                return "Restarted the exam proctor."
        if sess.state == S.GRADING and not self.proctor_alive(sess):
            sess.transition(S.GRADING_INTERRUPTED)
            return "Grading was interrupted; it will resume where it stopped."
        if sess.state == S.PROVISIONING:
            sess.transition(S.PROVISION_FAILED, error="interrupted")
            return "Lab preparation was interrupted. Retry to continue."
        return ""

    def resume(self, sess: S.Session) -> None:
        """INTERRUPTED (host reboot) → IN_PROGRESS: start the lab again without re-provisioning."""
        lab = self.lab(sess.exam)
        lab.prepare_host()
        lab.start_all()
        lab.wait_all([n for n in lab.names() if n not in sess.broken_nodes], timeout=600)
        sess.resume_clock()           # start_all woke the VMs of an exam paused before the restart
        sess.transition(S.IN_PROGRESS)
        sess.tick()
        if sess.duration_s:
            self.launch_proctor(sess)

    # --- node controls ---------------------------------------------------------------------------
    def power_on(self, sess: S.Session, node: str) -> None:
        self._not_paused(sess)
        self.lab(sess.exam).start_all([node])
        sess.event("power_on", node=node)

    def reset(self, sess: S.Session, node: str) -> None:
        self._not_paused(sess)
        lab = self.lab(sess.exam)
        lab.hv.reset(lab.vm(node).domain)
        sess.event("reset", node=node)

    def reset_to_start(self, sess: S.Session, node: str) -> None:
        self._not_paused(sess)
        lab = self.lab(sess.exam)
        lab.revert(EXAM_START, [node])
        lab.start_all([node])
        sess.incident(node, "reset-to-start", "was reset to the exam starting point by the candidate")

    # --- presentation helpers -----------------------------------------------------------------------
    def selected(self, sess: S.Session) -> list[SelectedTask]:
        bank = self.bank(sess.exam)
        return [SelectedTask(t["number"], bank.tasks[t["task"]], t["params"], t["points"]) for t in sess.tasks]

    def rendered(self, sess: S.Session) -> list[dict[str, Any]]:
        lab = self.lab(sess.exam)
        facts = lab.facts()
        out = []
        for s in self.selected(sess):
            ctx = {**s.params, "lab": facts}
            out.append({
                "number": s.number, "id": s.task.id, "title": render.render(s.task.title, ctx),
                "prompt": render.render(s.task.prompt, ctx), "difficulty": s.task.difficulty,
                "points": s.points, "node": s.task.node, "estimated_minutes": s.task.estimated_minutes,
                "console_only": s.task.console_only,
            })
        return out

    def size_console(self, sess: S.Session, node: str, cols: int, rows: int) -> bool:
        """Give a node's serial console the size of the window showing it. The kernel tells the
        program on the console (SIGWINCH), so the shell and full-screen programs redraw at once."""
        cols, rows = max(2, min(int(cols), 500)), max(2, min(int(rows), 300))
        lab = self.lab(sess.exam)
        res = remote.run_script(lab.target(node), f"stty -F /dev/ttyS0 rows {rows} cols {cols}\n", timeout=20)
        return res.ok

    def console_login(self, sess: S.Session, node: str, markdown: bool = False) -> str:
        """How to log in on a node's console, as the exam instructions give it."""
        pw, q = sess.given.get(node), "`" if markdown else ""
        if pw and sess.own_password:
            return f"Log in as {q}root{q} with your own root password"
        return f"Log in as {q}root{q}, password: {q}{pw}{q}" if pw else "Its root password is not given: see the tasks"

    def candidate_info(self, sess: S.Session, *, open_code_server: bool = True) -> dict[str, Any]:
        """What the instructions give the candidate. `open_code_server=False` leaves the SSH tunnel
        to code-server alone (the Exam Desk opens it from its own button)."""
        lab = self.lab(sess.exam)
        facts = lab.facts()
        nodes = []
        for v in lab.vms:
            if v.spec.role == "utility":
                continue
            nodes.append({"name": v.name, "fqdn": v.spec.fqdn, "ip": v.lab_ip,
                          "root_password": sess.given.get(v.name), "domain": v.domain,
                          "nic": facts[v.name].get("nic", "")})
        info: dict[str, Any] = {
            "exam": sess.exam, "nodes": nodes, "domain": labfacts.DOMAIN, "utility": facts["utility_fqdn"],
            "repo_baseos": facts["repo_baseos"], "repo_appstream": facts["repo_appstream"],
            "network": facts["network"], "gateway": facts["gateway"], "dns": facts["dns"]}
        if sess.exam == "rhce":
            ctl = lab.vm("control")
            info["accounts"] = dict(sess.accounts)
            info["control"] = {"fqdn": ctl.spec.fqdn, "ip": ctl.lab_ip, "user": labfacts.CONTROL_USER,
                               "project_dir": facts["project_dir"]}
            info["inventory_md"] = facts["inventory_md"]
            info["git_url"] = facts["git_url"]
            info["code_server_enabled"] = bool(self.settings.code_server)
            info["code_server"] = self.code_server_url(sess) if self.settings.code_server and open_code_server else ""
        return info

    def code_server_url(self, sess: S.Session) -> str:
        """Where the candidate opens code-server: an SSH tunnel on this host's 127.0.0.1.
        code-server listens on control's loopback only, so the tunnel is the one way in (and
        browsers give the clipboard, web views and service workers to localhost or HTTPS only).
        "" outside a running exam; if the tunnel can't be opened, the reason, to show in the
        address's place."""
        if sess.state not in (S.READY, S.IN_PROGRESS, S.INTERRUPTED):
            return ""
        label = f"code-{sess.id}"
        unavailable = ("not available right now: the SSH tunnel to control could not be opened "
                       "(is control running? Open the instructions again to retry)")
        try:
            if not (sess.code_port and remote.tunnel_alive(label)):
                port = remote.free_local_port(sess.code_port or CODE_SERVER_LOCAL_PORT)
                if not remote.open_tunnel(self.lab(sess.exam).target("control"), label, port, 8080):
                    return unavailable
                if port != sess.code_port:
                    sess.code_port = port
                    sess.save()
        except OSError:
            return unavailable
        return f"http://127.0.0.1:{sess.code_port}/?folder={labfacts.PROJECT_DIR}"

    @staticmethod
    def close_code_server(sess: S.Session) -> None:
        if sess.exam == "rhce":
            remote.close_tunnel(f"code-{sess.id}")

    def solutions(self, sess: S.Session) -> dict[int, str]:
        out = {}
        for s in self.selected(sess):
            md = s.task.solution_md.read_text(encoding="utf-8") if s.task.solution_md.exists() else ""
            ctx = {**s.params, "lab": self.lab(sess.exam).facts()}
            try:
                md = render.render(md, ctx)
            except render.RenderError:
                pass
            out[s.number] = md
        return out
