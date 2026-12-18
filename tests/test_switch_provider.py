"""Changing the hypervisor from Settings: checked first, then a prepared exam is abandoned, the
current lab's VMs are shut down, and the setting saved. An exam at work stops it."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from autorelabel import config, doctor, paths
from autorelabel import session as S
from autorelabel.engine import Engine, EngineError


@pytest.fixture()
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setattr(paths, "HISTORY_FILE", tmp_path / "history.jsonl")
    monkeypatch.setenv("VBOX_USER_HOME", "")
    (tmp_path / "x.iso").write_bytes(b"0")
    config.save(config.Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso")))
    rec = SimpleNamespace(running={"rhcsa": ["utility", "node1", "node2"]}, shutdowns=0, problem="")
    monkeypatch.setattr(doctor, "provider_problem", lambda p: rec.problem)

    def shutdown_labs(self, on_step=None):
        rec.shutdowns += 1
        rec.running = {}
        return []

    monkeypatch.setattr(Engine, "running_labs", lambda self: rec.running)
    monkeypatch.setattr(Engine, "shutdown_labs", shutdown_labs)
    monkeypatch.setattr(Engine, "close_code_server", staticmethod(lambda sess: None))
    monkeypatch.setattr("autorelabel.box.box_status", lambda *_a, **_k: (False, "not built"))
    return rec


def session(state: str) -> S.Session:
    s = S.Session(id="20261209-100000-cccccc", exam="rhcsa", mode="exam", seed=1, created=0.0, state=state,
                  provider="libvirt")
    s.save()
    S.set_current(s)
    return s


def test_switching_shuts_the_lab_down_and_abandons_a_prepared_exam(setup):
    sess = session(S.READY)
    done = Engine().switch_provider("virtualbox")
    assert config.load().provider == "virtualbox"
    assert setup.shutdowns == 1 and S.load(sess.id).state == S.ABANDONED
    assert len(done) == 2


@pytest.mark.parametrize("state", [S.IN_PROGRESS, S.INTERRUPTED, S.LOCKED, S.GRADING, S.PROVISIONING])
def test_an_exam_at_work_stops_the_switch(setup, state):
    session(state)
    assert "Finish it first" in Engine().provider_switch_problem("virtualbox")
    with pytest.raises(EngineError):
        Engine().switch_provider("virtualbox")
    assert config.load().provider == "libvirt" and setup.shutdowns == 0


def test_a_hypervisor_this_host_cant_run_stops_the_switch(setup):
    setup.problem = "VirtualBox: not installed"
    assert Engine().provider_switch_problem("virtualbox") == "VirtualBox: not installed"
    assert Engine().provider_switch_problem("libvirt") == ""             # no change: nothing to check


def test_settings_switches_after_asking(setup):
    from textual.widgets import Button, Input, RadioButton

    from autorelabel.tui.app import AutorelabelApp
    from autorelabel.tui.common import Confirm
    from autorelabel.tui.screens import HomeScreen, SettingsScreen

    session(S.GRADED)

    async def run() -> None:
        app = AutorelabelApp()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            app.push_screen(SettingsScreen())
            await pilot.pause()
            screen = app.screen
            assert screen.query_one("#labnet", Input).display and not screen.query_one("#labnet-vb", Input).display
            screen.query_one("#prov-virtualbox", RadioButton).value = True
            await pilot.pause()
            assert screen.query_one("#labnet-vb", Input).display and not screen.query_one("#labnet", Input).display
            screen.query_one("#save", Button).press()
            for _ in range(20):
                await pilot.pause()
                if isinstance(app.screen, Confirm):
                    break
            assert isinstance(app.screen, Confirm)
            assert "box isn't built yet" in str(app.screen._body) and "/dev/sdb" in str(app.screen._body)
            app.screen.query_one("#yes", Button).press()
            for _ in range(30):
                await pilot.pause()
                if isinstance(app.screen, HomeScreen):
                    break
            assert isinstance(app.screen, HomeScreen)

    asyncio.run(run())
    assert config.load().provider == "virtualbox" and setup.shutdowns == 1
