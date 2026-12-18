"""Pausing an exam on purpose: the clock stands still, the lab's VMs are suspended, and the
proctor neither warns nor locks while it lasts. Usable from the text interface, the Exam Desk and
the command line."""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from autorelabel import config, paths, proctor
from autorelabel import lab as lab_mod
from autorelabel import session as S
from autorelabel.engine import Engine, EngineError


@pytest.fixture()
def sess(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setattr(S, "boot_id", lambda: "boot-A")
    s = S.Session(id="20261207-100000-aaaaaa", exam="rhcsa", mode="exam", seed=1, created=0.0,
                  duration_s=600, state=S.IN_PROGRESS, started=1000.0)
    s.save()
    S.set_current(s)
    return s


class FakeLab:
    def __init__(self):
        self.calls: list[str] = []

    def pause_all(self):
        self.calls.append("pause_all")

    def resume_all(self):
        self.calls.append("resume_all")


@pytest.fixture()
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CONFIG_FILE", tmp_path / "config.json")
    config.save(config.Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso")))
    eng = Engine()
    lab = FakeLab()
    monkeypatch.setattr(eng, "lab", lambda exam: lab)
    monkeypatch.setattr(eng, "proctor_alive", lambda s: True)
    monkeypatch.setattr(eng, "close_code_server", lambda s: None)
    return SimpleNamespace(eng=eng, lab=lab)


def test_a_pause_is_not_counted_with_heartbeats(sess):
    sess.tick(now=1000.0)
    sess.tick(now=1005.0)
    sess.pause_clock(now=1008.0)                 # the 3 s since the last heartbeat count
    for t in (1013.0, 1018.0, 1500.0):           # the proctor keeps ticking while paused
        sess.tick(now=t)
    assert sess.elapsed(now=1600.0) == pytest.approx(8.0)
    sess.resume_clock(now=1600.0)
    sess.tick(now=1605.0)
    assert sess.elapsed(now=1605.0) == pytest.approx(13.0)
    assert sess.paused_s == pytest.approx(592.0)


def test_a_pause_is_not_counted_on_the_wall_clock(sess):
    sess.forgive_downtime = False
    sess.pause_clock(now=1100.0)
    assert sess.elapsed(now=1400.0) == pytest.approx(100.0)
    sess.resume_clock(now=1400.0)
    assert sess.elapsed(now=1450.0) == pytest.approx(150.0)


def test_pause_suspends_the_lab_and_resume_wakes_it_first(engine, sess):
    engine.eng.pause(sess)
    assert S.load(sess.id).paused
    with pytest.raises(EngineError):
        engine.eng.pause(S.load(sess.id))                 # already paused
    engine.eng.unpause(S.load(sess.id))
    loaded = S.load(sess.id)
    assert not loaded.paused and loaded.paused_s >= 0
    assert engine.lab.calls == ["pause_all", "resume_all"]
    events = [line for line in loaded.journal.read_text().splitlines() if '"paused"' in line or '"unpaused"' in line]
    assert len(events) == 2


def test_only_a_timed_exam_in_progress_can_be_paused(engine, sess):
    sess.duration_s = 0
    assert engine.eng.can_pause(sess)
    sess.duration_s, sess.state = 600, S.READY
    assert engine.eng.can_pause(sess)


def test_node_controls_wait_for_the_resume(engine, sess):
    engine.eng.pause(sess)
    paused = S.load(sess.id)
    for fn in (engine.eng.power_on, engine.eng.reset, engine.eng.reset_to_start):
        with pytest.raises(EngineError):
            fn(paused, "node1")


def test_submitting_a_paused_exam_ends_the_pause(engine, sess):
    engine.eng.pause(sess)
    paused = S.load(sess.id)
    engine.eng.submit(paused)
    locked = S.load(sess.id)
    assert locked.state == S.LOCKED and not locked.paused


def test_the_proctor_neither_warns_nor_locks_while_paused(sess, tmp_path, monkeypatch):
    sess.pause_clock(now=time.time() - 10_000)            # paused long ago, with all the time used up?
    sess.save()
    monkeypatch.setattr(lab_mod, "STATE_FILE", tmp_path / "lab.json")
    (tmp_path / "lab.json").write_text("{}")
    monkeypatch.setattr(proctor, "_notify", lambda *a: pytest.fail("warned while paused"))
    monkeypatch.setattr(proctor, "_wall", lambda *a: pytest.fail("warned while paused"))
    monkeypatch.setattr(proctor, "_health", lambda *a: pytest.fail("health check while paused"))
    fake = SimpleNamespace(lock=lambda *a, **k: pytest.fail("locked while paused"))
    monkeypatch.setattr(proctor, "Engine", lambda: fake)
    rounds = []

    def sleep(_s):
        rounds.append(1)
        if len(rounds) == 3:
            s = S.load(sess.id)
            s.transition(S.ABANDONED)                     # ends the loop

    monkeypatch.setattr(proctor.time, "sleep", sleep)
    assert proctor._loop(sess.id) == 0
    assert len(rounds) == 3


def test_the_exam_desk_pauses_and_resumes(engine, sess, monkeypatch):
    import asyncio

    from autorelabel.desk import server

    desk = server.Desk.__new__(server.Desk)
    desk.snapshot, desk.controls, desk.terminals = {"nodes": [{"name": "node1"}], "tasks": []}, set(), {}
    desk.load_session = lambda: S.load(sess.id)
    desk._engine = lambda: engine.eng

    async def refresh(with_nodes=False):
        desk.snapshot = {**desk.snapshot, "state": S.load(sess.id).state, "paused": S.load(sess.id).paused}

    desk.refresh = refresh
    assert asyncio.run(desk._act({"do": "pause"})) is None
    assert S.load(sess.id).paused and desk._read_only()            # shells take no input while paused
    assert "paused" in asyncio.run(desk._act({"do": "shell", "node": "node1"}))["error"]
    assert asyncio.run(desk._act({"do": "resume"})) is None
    assert not S.load(sess.id).paused and not desk._read_only()


def test_the_command_line_pauses_and_resumes(engine, sess, monkeypatch, capsys):
    import argparse

    from autorelabel import commands

    monkeypatch.setattr(commands, "_engine", lambda: engine.eng)
    assert commands.cmd_exam_pause(argparse.Namespace()) == 0
    assert S.load(sess.id).paused
    assert commands.cmd_exam_pause(argparse.Namespace()) == 1          # already paused
    assert commands.cmd_exam_resume(argparse.Namespace()) == 0
    assert not S.load(sess.id).paused
    assert "Resumed" in capsys.readouterr().out


def test_the_pause_screen_closes_when_the_exam_is_resumed_elsewhere(engine, sess):
    import asyncio

    from textual.app import App

    from autorelabel.tui.exam import PausedScreen

    engine.eng.pause(sess)

    class Base(App[None]):
        def on_mount(self) -> None:
            self.push_screen(PausedScreen(sess.id, engine.eng))

    async def run() -> None:
        app = Base()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, PausedScreen)
            engine.eng.unpause(S.load(sess.id))           # the Exam Desk or the command line resumed it
            await pilot.pause(1.3)
            assert not isinstance(app.screen, PausedScreen)

    asyncio.run(run())


def test_p_on_the_pause_screen_resumes(engine, sess):
    import asyncio

    from textual.app import App

    from autorelabel.tui.exam import PausedScreen

    engine.eng.pause(sess)

    class Base(App[None]):
        def on_mount(self) -> None:
            self.push_screen(PausedScreen(sess.id, engine.eng))

    async def run() -> None:
        app = Base()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("p")
            await app.workers.wait_for_complete()
            await pilot.pause(0.2)
            assert not S.load(sess.id).paused
            assert not isinstance(app.screen, PausedScreen)

    asyncio.run(run())
