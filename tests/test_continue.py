"""After the grade: retake the same exam, or carry it on from where it was submitted. The lab is
saved as submitted (memory included) before grading; continuing puts it back, runs the clock with
the time that was left, and keeps the grading in the session's grading history."""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from autorelabel import config, paths
from autorelabel import engine as engine_mod
from autorelabel import session as S
from autorelabel.engine import PRE_SUBMIT, Engine, EngineError
from autorelabel.grader import all_gradings, gradings


class FakeLab:
    def __init__(self):
        self.vms = [SimpleNamespace(name=n, domain=f"lab-{n}") for n in ("utility", "node1", "node2")]
        self.snaps: dict[str, set[str]] = {v.domain: set() for v in self.vms}
        self.hv = SimpleNamespace(snapshots=lambda d: sorted(self.snaps[d]),
                                  snapshot_delete=lambda d, n: self.snaps[d].discard(n))
        self._state: dict = {}
        self.calls: list[str] = []
        self.fail_snapshot = False

    def state(self):
        return dict(self._state)

    def save_state(self, **updates):
        self._state.update(updates)

    def exists(self):
        return True

    def names(self):
        return [v.name for v in self.vms]

    def snapshot_live(self, name, description=""):
        if self.fail_snapshot:
            raise RuntimeError("no space left")
        for snaps in self.snaps.values():
            snaps.add(name)
        self.calls.append(f"snapshot_live {name}")

    def revert(self, name, nodes=None):
        self.calls.append(f"revert {name}")

    def prepare_host(self):
        pass

    def resume_all(self):
        self.calls.append("resume_all")

    def start_all(self, names=None):
        self.calls.append("start_all")

    def pause_all(self):
        self.calls.append("pause_all")

    def wait_all(self, names=None, timeout=0):
        return []


@pytest.fixture()
def t(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setattr(paths, "HISTORY_FILE", tmp_path / "history.jsonl")
    monkeypatch.setattr(S, "boot_id", lambda: "boot-A")
    config.save(config.Settings(provider="libvirt", storage_dir=str(tmp_path), iso_path=str(tmp_path / "x.iso")))
    eng = Engine()
    lab = FakeLab()
    monkeypatch.setattr(eng, "lab", lambda exam: lab)
    monkeypatch.setattr(eng, "bank", lambda exam: None)
    monkeypatch.setattr(eng, "launch_proctor", lambda sess: lab.calls.append("proctor"))
    monkeypatch.setattr(eng, "close_code_server", lambda sess: None)
    scores = iter([180.0, 240.0, 250.0])

    class FakeGrader:
        def __init__(self, sess, lab, bank, on_event):
            self.sess = sess

        def grade(self, reboot=True):
            (self.sess.dir / "grading.json").write_text("{}")          # the checkpoint
            score = next(scores)
            return {"scaled_score": score, "passed": score >= 210, "graded_at": time.time(), "tasks": [],
                    "total_points": 300, "pass_mark": 210}

    def write_report(sess, bank, results):
        sess.report_file.write_text(f"score {results['scaled_score']}")
        sess.results_file.write_text(json.dumps(results))

    monkeypatch.setattr(engine_mod, "Grader", FakeGrader)
    monkeypatch.setattr(engine_mod, "write_report", write_report)
    sess = S.Session(id="20261209-100000-aaaaaa", exam="rhcsa", mode="exam", seed=1, created=0.0,
                     duration_s=3600, state=S.IN_PROGRESS, started=time.time() - 1000, forgive_downtime=False)
    sess.save()
    S.set_current(sess)
    return SimpleNamespace(eng=eng, lab=lab, sess=sess)


def submit_and_grade(t) -> S.Session:
    sess = S.load(t.sess.id)
    t.eng.submit(sess)
    t.eng.grade(S.load(sess.id))
    return S.load(sess.id)


def test_the_lab_is_saved_as_submitted_before_grading(t):
    graded = submit_and_grade(t)
    assert graded.state == S.GRADED
    assert t.lab.calls[:2] == ["pause_all", f"snapshot_live {PRE_SUBMIT}"]       # suspended, then saved
    assert t.eng.can_continue(graded) == ""


def test_continuing_restores_the_submission_and_the_time_that_was_left(t):
    graded = submit_and_grade(t)
    left = graded.remaining()
    graded.started -= 600                   # submitted ten minutes ago: the results screen is not counted
    graded.ended -= 600
    graded.save()
    t.lab.calls.clear()
    back = t.eng.continue_exam(S.load(graded.id))
    assert back.state == S.IN_PROGRESS and back.ended is None and not back.paused
    assert back.remaining() == pytest.approx(left, abs=2)
    assert t.lab.calls[:3] == [f"revert {PRE_SUBMIT}", "resume_all", "start_all"]
    assert "proctor" in t.lab.calls and S.current().id == back.id
    assert not back.results_file.exists() and not (back.dir / "grading.json").exists()   # grades afresh
    assert [g["results"]["scaled_score"] for g in gradings(back)] == [180.0]


def test_submitting_again_keeps_every_grading(t):
    submit_and_grade(t)
    t.eng.continue_exam(S.load(t.sess.id))
    again = submit_and_grade(t)
    history = all_gradings(again)
    assert [(g["number"], g["results"]["scaled_score"], g["current"]) for g in history] == \
        [(1, 180.0, False), (2, 240.0, True)]
    assert history[0]["report"] == "score 180.0"
    lines = [json.loads(x) for x in paths.HISTORY_FILE.read_text().splitlines()] if paths.HISTORY_FILE.exists() else []
    assert all(x.get("grading", 1) in (1, 2) for x in lines)


def test_a_retake_ends_the_chance_to_continue(t):
    graded = submit_and_grade(t)
    t.eng._drop_submission(t.lab, "rhcsa")                # what retake and prepare do first
    assert "no longer holds" in t.eng.can_continue(graded)
    assert all(PRE_SUBMIT not in snaps for snaps in t.lab.snaps.values())
    with pytest.raises(EngineError):
        t.eng.continue_exam(graded)


def test_no_time_left_cannot_be_continued(t):
    sess = S.load(t.sess.id)
    sess.started = time.time() - 4000
    sess.save()
    graded = submit_and_grade(t)
    assert "No time" in t.eng.can_continue(graded)


def test_a_failed_save_does_not_stop_the_grade(t):
    t.lab.fail_snapshot = True
    graded = submit_and_grade(t)
    assert graded.state == S.GRADED
    assert t.eng.can_continue(graded)
    assert "submission_not_saved" in graded.journal.read_text()


def test_the_exam_desk_shows_the_gradings_and_asks_the_lab_once(t, monkeypatch):
    from autorelabel.desk import state as desk_state

    submit_and_grade(t)
    t.eng.continue_exam(S.load(t.sess.id))
    submit_and_grade(t)
    asked = []
    real = t.eng.can_continue
    monkeypatch.setattr(t.eng, "can_continue", lambda s: asked.append(1) or real(s))
    load = lambda: S.load(t.sess.id)                 # noqa: E731
    first = desk_state.snapshot(load, lambda: t.eng, {})
    second = desk_state.snapshot(load, lambda: t.eng, first)
    r = second["result"]
    assert [(g["number"], g["score"], g["current"]) for g in r["gradings"]] == [(1, 180.0, False), (2, 240.0, True)]
    assert r["score"] == 240.0 and r["continueWhy"] == "" and len(asked) == 1


def test_the_exam_desk_continues(t):
    from autorelabel.desk import server

    submit_and_grade(t)
    desk = server.Desk.__new__(server.Desk)
    desk.snapshot, desk.controls, desk.terminals = {"nodes": [], "tasks": []}, set(), {}
    desk.load_session = lambda: S.load(t.sess.id)
    desk._engine = lambda: t.eng

    async def refresh(with_nodes=False):
        pass

    async def broadcast(message):
        pass

    desk.refresh, desk._broadcast = refresh, broadcast
    assert asyncio.run(desk._act({"do": "continue"})) is None
    assert S.load(t.sess.id).state == S.IN_PROGRESS
    assert "graded" in asyncio.run(desk._act({"do": "retake"}))["error"]


def test_the_results_screen_offers_both_ways_and_the_history(t):
    from textual.app import App
    from textual.widgets import Button

    from autorelabel.tui.exam import ResultsScreen

    submit_and_grade(t)
    t.eng.continue_exam(S.load(t.sess.id))
    graded = submit_and_grade(t)

    class Base(App[None]):
        def on_mount(self) -> None:
            self.push_screen(ResultsScreen(graded))

    async def run() -> None:
        app = Base()
        async with app.run_test(size=(140, 40)) as pilot:
            screen = app.screen
            screen.engine = t.eng
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert not screen.query_one("#retake", Button).disabled
            assert not screen.query_one("#gradings", Button).disabled
            assert "Grading 2 of 2" in str(screen.query_one("#gradings-line").render())
            await pilot.press("g")
            await pilot.pause()
            await pilot.click("#g1")
            await pilot.pause()
            assert isinstance(app.screen, ResultsScreen) and app.screen.results["scaled_score"] == 180.0

    asyncio.run(run())


def test_only_the_latest_submission_is_kept():
    """One "pre-submit" snapshot per VM: a new submission replaces the last one, never adds to it."""
    from autorelabel.lab import Lab
    from autorelabel.proc import Result

    snaps: dict[str, list[str]] = {"lab-node1": ["baseline", "exam-start", PRE_SUBMIT], "lab-node2": ["baseline"]}

    def create(d, n, desc=""):
        snaps[d].append(n)
        return Result([], 0, "", "", 0.0)

    lab = Lab.__new__(Lab)
    lab.vms = [SimpleNamespace(name=n, domain=f"lab-{n}") for n in ("node1", "node2")]
    lab.hv = SimpleNamespace(snapshots=lambda d: list(snaps[d]), snapshot_create=create,
                             snapshot_delete=lambda d, n: snaps[d].remove(n))
    for _ in range(3):
        lab.snapshot_live(PRE_SUBMIT)
    assert snaps == {"lab-node1": ["baseline", "exam-start", PRE_SUBMIT], "lab-node2": ["baseline", PRE_SUBMIT]}
