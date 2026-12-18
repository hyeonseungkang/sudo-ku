"""Quitting the TUI asks before it shuts down lab VMs, and only when no session needs them."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from autorelabel import config, paths, remote
from autorelabel import lab as lab_mod
from autorelabel import session as S
from autorelabel.config import Settings
from autorelabel.engine import Engine
from autorelabel.tui.app import AutorelabelApp
from autorelabel.tui.common import Choice, OperationScreen


def _ok():
    return SimpleNamespace(ok=True)


class FakeHV:
    """States by domain; `sticky` domains ignore the power button."""

    def __init__(self, states: dict[str, str], sticky: tuple[str, ...] = ()):
        self.states, self.sticky, self.calls = dict(states), sticky, []

    def state(self, dom):
        return (self.states.get(dom, "missing"), "")

    def resume(self, dom):
        self.calls.append(("resume", dom))
        self.states[dom] = "running"
        return _ok()

    def shutdown(self, dom, wait=120):
        self.calls.append(("shutdown", dom))
        if self.states[dom] == "paused":
            return False                       # a suspended VM can't answer the power button
        if dom not in self.sticky:
            self.states[dom] = "shut off"
        return dom not in self.sticky

    def destroy(self, dom):
        self.calls.append(("destroy", dom))
        self.states[dom] = "shut off"
        return _ok()


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    settings = Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso"))
    lab = lab_mod.Lab(settings, "rhcsa")
    monkeypatch.setattr(lab, "target", lambda name: name)
    monkeypatch.setattr(remote, "close_master", lambda t: None)
    monkeypatch.setattr(lab_mod.time, "sleep", lambda s: None)
    return lab


def test_shutdown_all_shuts_down_running_vms_and_leaves_the_others(lab):
    lab.hv = FakeHV({"autorelabel-rhcsa-utility": "running", "autorelabel-rhcsa-node1": "paused",
                     "autorelabel-rhcsa-node2": "shut off"})
    assert lab.running() == ["utility", "node1"]
    assert lab.shutdown_all() == []
    assert lab.running() == []
    assert ("resume", "autorelabel-rhcsa-node1") in lab.hv.calls          # woken before the power button
    assert ("shutdown", "autorelabel-rhcsa-node2") not in lab.hv.calls    # already off: untouched
    assert not [c for c in lab.hv.calls if c[0] == "destroy"]


def test_shutdown_all_powers_off_a_vm_that_ignores_the_power_button(lab):
    lab.hv = FakeHV({"autorelabel-rhcsa-utility": "running", "autorelabel-rhcsa-node1": "running"},
                    sticky=("autorelabel-rhcsa-node1",))
    assert lab.shutdown_all(wait=0) == ["node1"]
    assert lab.hv.calls[-1] == ("destroy", "autorelabel-rhcsa-node1")
    assert lab.running() == []


@pytest.mark.parametrize("state, in_use", [
    (S.GRADED, False), (S.ABANDONED, False), (S.READY, False), (S.INTERRUPTED, False), (S.IN_PROGRESS, True),
    (S.LOCKED, True), (S.GRADING, True), (S.GRADING_INTERRUPTED, True), (S.PROVISIONING, True),
])
def test_only_a_session_at_work_keeps_its_lab_running(state, in_use):
    """A prepared exam lets its VMs be shut down: starting it boots them first."""
    assert Engine.lab_in_use(SimpleNamespace(state=state)) is in_use
    assert Engine.lab_in_use(None) is False


# --- the TUI ---------------------------------------------------------------------------------

@pytest.fixture()
def tui(tmp_path, monkeypatch):
    """A configured app whose quit sees the given running VMs; records shutdown requests."""
    monkeypatch.setattr(paths, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(paths, "HISTORY_FILE", tmp_path / "history.jsonl")
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setenv("VBOX_USER_HOME", "")
    (tmp_path / "x.iso").write_bytes(b"0")
    config.save(Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso")))
    monkeypatch.setattr("autorelabel.box.box_status", lambda *_a, **_k: (True, "test box"))
    rec = SimpleNamespace(running={"rhcsa": ["utility", "node1", "node2"]}, session=None, shutdowns=0,
                          asked=0)

    def running_labs(self):
        rec.asked += 1
        return rec.running

    def shutdown_labs(self, on_step=None):
        rec.shutdowns += 1
        rec.running = {}
        return []

    monkeypatch.setattr(Engine, "running_labs", running_labs)
    monkeypatch.setattr(Engine, "shutdown_labs", shutdown_labs)
    monkeypatch.setattr(S, "current", lambda: rec.session)
    monkeypatch.setattr(Engine, "recover", lambda self, sess: "")      # the app checks the session on start
    return rec


def _quit_and_answer(answer: str | None):
    """Press q, then the dialog's button (None: Escape). Returns (app, dialog seen, still running)."""
    async def run():
        app = AutorelabelApp()
        exits = []
        real_exit = app.exit
        app.exit = lambda *a, **k: exits.append(1) or real_exit(*a, **k)
        seen = False
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("q")
            await pilot.pause()
            seen = isinstance(app.screen, Choice)
            if seen:
                if answer is None:
                    await pilot.press("escape")
                else:
                    app.screen.query_one(f"#{answer}").press()
                for _ in range(20):
                    await pilot.pause()
                    if exits or not isinstance(app.screen, OperationScreen):
                        break
            return seen, not exits

    return asyncio.run(run())


def test_quit_asks_and_keeping_the_vms_shuts_nothing_down(tui):
    seen, alive = _quit_and_answer("keep")
    assert seen and not alive
    assert tui.shutdowns == 0


def test_quit_shuts_the_vms_down_only_when_asked_to(tui):
    seen, alive = _quit_and_answer("shutdown")
    assert seen and not alive
    assert tui.shutdowns == 1


@pytest.mark.parametrize("answer", ["cancel", None])
def test_cancel_stays_in_autorelabel(tui, answer):
    seen, alive = _quit_and_answer(answer)
    assert seen and alive
    assert tui.shutdowns == 0


def test_no_question_when_no_vm_runs(tui):
    tui.running = {}
    seen, alive = _quit_and_answer("keep")
    assert not seen and not alive and tui.shutdowns == 0


def test_no_question_while_a_session_needs_the_lab(tui):
    tui.session = SimpleNamespace(state=S.IN_PROGRESS, exam="rhcsa", mode="exam")
    seen, alive = _quit_and_answer("keep")
    assert not seen and not alive
    assert tui.asked == 0 and tui.shutdowns == 0


def test_a_prepared_exam_lets_the_vms_be_shut_down(tui):
    tui.session = SimpleNamespace(state=S.READY, exam="rhcsa", mode="exam")
    seen, alive = _quit_and_answer("shutdown")
    assert seen and not alive
    assert tui.shutdowns == 1


def test_starting_a_prepared_exam_boots_its_vms_before_the_clock(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setenv("VBOX_USER_HOME", "")
    config.save(Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso")))
    eng = Engine()
    calls: list[str] = []
    lab = SimpleNamespace(names=lambda: ["utility", "node1", "node2"], running=lambda: [],
                          prepare_host=lambda: None, start_all=lambda: calls.append("start_all"),
                          wait_all=lambda names, timeout=0: calls.append(f"wait {','.join(names)}") or [])
    monkeypatch.setattr(eng, "lab", lambda exam: lab)
    monkeypatch.setattr(eng, "launch_proctor", lambda sess: calls.append("proctor"))
    sess = S.Session(id="20261209-100000-bbbbbb", exam="rhcsa", mode="exam", seed=1, created=0.0, duration_s=600,
                     state=S.READY, broken_nodes=["node2"])
    sess.save()
    steps: list[str] = []
    eng.start(sess, on_step=steps.append)
    assert calls == ["start_all", "wait utility,node1", "proctor"]          # node2 starts unbootable on purpose
    assert steps == ["Starting the lab VMs"]
    assert S.load(sess.id).state == S.IN_PROGRESS
