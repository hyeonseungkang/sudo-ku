"""Exam screens: instructions, the exam itself, grading, results and practice."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import (
    Button,
    Footer,
    Label,
    ListItem,
    ListView,
    Markdown,
    OptionList,
    ProgressBar,
    Static,
)
from textual.widgets.option_list import Option

from .. import report
from .. import session as S
from ..engine import Engine
from ..fsutil import read_json
from ..grader import all_gradings
from ..termtype import ssh_env
from .common import Choice, Confirm, Message

BADGE = {"easy": ("easy", "green"), "medium": ("medium", "yellow"), "hard": ("hard", "red")}
TASK_LIST_CELLS = 45        # #task-list in theme.tcss: 46 cells, less its border


def fit(text: str, cells: int) -> str:
    """`text` cut to `cells` characters, ending in "…" when it was shortened."""
    return text if len(text) <= cells else text[: max(cells - 1, 0)] + "…"


def fmt_clock(seconds: float) -> str:
    seconds = int(max(0, seconds))
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


# --------------------------------------------------------------------------- Pause
class PausedScreen(ModalScreen[None]):
    """Covers the exam while it is paused: the clock stands still and the nodes are suspended.
    Closes itself when the exam is resumed elsewhere (the Exam Desk, the command line)."""

    BINDINGS = [Binding("p", "resume", "Resume"), Binding("enter", "resume", "Resume", show=False)]

    def __init__(self, session_id: str, engine: Engine):
        super().__init__()
        self.session_id, self.engine = session_id, engine
        self.resuming = False

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("⏸ Exam paused", classes="title")
            yield Static(id="paused-body")
            with Horizontal(id="dialog-buttons"):
                yield Button("Resume (p)", id="resume", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self.poll()
        self.set_interval(1.0, self.poll)

    def poll(self) -> None:
        sess = S.load(self.session_id)
        if not sess.paused or sess.state != S.IN_PROGRESS:
            self.dismiss(None)
            return
        paused_for = time.time() - (sess.paused_at or time.time())
        state = "Waking the nodes up…" if self.resuming else "Press p or Enter to resume."
        self.query_one("#paused-body", Static).update(
            f"Time left: {fmt_clock(sess.remaining())} (not counting)\n"
            f"Paused for {fmt_clock(paused_for)}\n\n"
            "The nodes are suspended: terminals do not answer until you resume.\n" + state)

    def on_button_pressed(self, _event: Button.Pressed) -> None:
        self.action_resume()

    def action_resume(self) -> None:
        if self.resuming:
            return
        self.resuming = True
        self.poll()
        self.do_resume()

    @work(thread=True, exclusive=True, group="pause")
    def do_resume(self) -> None:
        try:
            self.engine.unpause(S.load(self.session_id))
        except Exception as exc:
            self.resuming = False
            self.app.call_from_thread(self.notify, f"Could not resume: {exc}", severity="error")
            return
        self.app.call_from_thread(self.poll)


# --------------------------------------------------------------------------- Instructions
class InstructionsScreen(Screen[bool]):
    """Shown before the timer starts (and on demand during the exam)."""

    BINDINGS = [("escape", "back", "Back")]

    def __init__(self, sess: S.Session, before_start: bool = True):
        super().__init__()
        self.sess = sess
        self.before_start = before_start

    def compose(self) -> ComposeResult:
        from .. import config
        from ..instructions import markdown

        text = markdown(self.sess, Engine().candidate_info(self.sess))
        if self.before_start and not self.sess.own_password and not config.load().root_password:
            text += ("\n\n> **Tip:** choose your own root password in **Settings** (press `s` on the Home "
                     "screen), and every node uses it from your next exam or practice, so you never have to look "
                     "it up.")
        with VerticalScroll():
            yield Markdown(text)
        with Horizontal(id="form-buttons"):
            if self.before_start:
                yield Button("Start the exam" if self.sess.duration_s else "Start", id="start", variant="success")
            yield Button("Back", id="back")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "start")

    def action_back(self) -> None:
        self.dismiss(False)


# --------------------------------------------------------------------------- Node actions
class NodeMenu(ModalScreen[str | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, node: str, state: str, user: str = "root"):
        super().__init__()
        self.node, self.state, self.user = node, state, user

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(f"{self.node}: {self.state}", classes="title")
            ol = OptionList(
                Option(f"SSH as {self.user}, beside the task (s; Ctrl+] returns here)", id="ssh"),
                Option(f"SSH as {self.user} in the whole window (returns here when you exit)", id="ssh-full"),
                Option("Serial console, beside the task (c; GRUB, emergency mode; Ctrl+] returns here)", id="console"),
                Option("Serial console in the whole window (Ctrl+] to leave)", id="console-full"),
                Option("Power on", id="power-on"),
                Option("Reset (hard reboot, like pressing the reset button)", id="reset"),
                Option("Reset to exam start (LOSES all work on this node)", id="reset-to-start"),
                Option("Cancel", id="cancel"),
            )
            yield ol

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(None if event.option.id == "cancel" else event.option.id)

    def action_cancel(self) -> None:
        self.dismiss(None)


# --------------------------------------------------------------------------- Exam
class ExamScreen(Screen[None]):
    BINDINGS = [
        Binding("d", "mark('done')", "Done"),
        Binding("f", "mark('flag')", "Flag"),
        Binding("n", "node", "Node actions"),
        Binding("s", "open('ssh')", "SSH", show=False),
        Binding("c", "open('console')", "Console", show=False),
        Binding("i", "instructions", "Instructions"),
        Binding("k", "check(False)", "Check now", show=False),
        Binding("r", "check(True)", "Check w/ reboot", show=False),
        Binding("v", "solution", "Solution", show=False),
        Binding("x", "submit", "Submit"),
        Binding("p", "pause", "Pause"),
        Binding("w", "desk", "Exam Desk (browser)"),
        Binding("escape", "leave", "Home (exam keeps running)"),
    ]

    def __init__(self, sess: S.Session):
        super().__init__()
        self.sess = sess
        self.engine = Engine()
        self.tasks = self.engine.rendered(sess)
        self.practice = sess.mode != "exam"
        self.node_names = [n["name"] for n in self.engine.candidate_info(sess)["nodes"]]
        self.node_index = 0
        self.warned: set[int] = set()

    def compose(self) -> ComposeResult:
        with Horizontal(id="exam-header"):
            yield Static(id="exam-title")
            yield Static(id="exam-clock")
        yield Static(id="exam-banner")
        with Horizontal(id="exam-body"):
            yield ListView(id="task-list")
            with VerticalScroll(id="task-view"):
                yield Markdown(id="task-md")
        yield Static(id="node-bar")
        yield Footer()

    def on_mount(self) -> None:
        from .term import close_all

        close_all(f"{self.sess.id}:", keep=True)     # an earlier session's shells: its nodes are gone
        lst = self.query_one("#task-list", ListView)
        for t in self.tasks:
            lst.append(ListItem(Label(self._task_label(t)), id=f"t{t['number']}"))
        lst.index = 0
        lst.focus()
        if self.practice:
            self.notify("Practice mode: k = check now, r = check after a reboot, v = show the solution.",
                        timeout=8)
        self.tick()
        self.set_interval(1.0, self.tick)
        self.set_interval(5.0, self.refresh_nodes)
        self.refresh_nodes()

    def _task_label(self, t: dict[str, Any]) -> Text:
        mark = self.sess.marks.get(str(t["number"]), "")
        sym = {"done": "✔ ", "flag": "⚑ "}.get(mark, "  ")
        text = Text()
        text.append(sym, style="green" if mark == "done" else "yellow")
        badge = BADGE[t["difficulty"]] if self.sess.show_difficulty else None
        # a long title must not push the difficulty out of the list
        room = TASK_LIST_CELLS - len(sym) - 4 - (len(badge[0]) + 2 if badge else 0)
        text.append(f"{t['number']:2}. {fit(t['title'], room)}")
        if badge:
            text.append(f"  {badge[0]}", style=f"dim {badge[1]}")
        return text

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.item is None:
            return
        number = int(event.item.id[1:])
        t = next(x for x in self.tasks if x["number"] == number)
        self.query_one("#task-md", Markdown).update(self.task_markdown(t))

    def task_markdown(self, t: dict[str, Any]) -> str:
        head = f"## Task {t['number']}: {t['title']}\n\n"
        meta = f"*{t['points']} points"
        if self.sess.show_difficulty:
            meta += f" · {t['difficulty']} · about {t['estimated_minutes']} min"
        meta += f" · on **{t['node']}**"
        if t.get("console_only"):
            meta += " · use the console"
        meta += "*\n\n"
        body = t["prompt"]
        if t.get("console_only"):
            body += (f"\n\n> **Console:** select {t['node']} in the bar below and press **c**, or run "
                     f"`./autorelabel console {t['node']}`. "
                     f"{self.engine.console_login(self.sess, t['node'], markdown=True)}.")
        return head + meta + body

    def tick(self) -> None:
        sess = self.sess = S.load(self.sess.id)
        if sess.state in (S.LOCKED, S.GRADING, S.GRADED, S.GRADING_INTERRUPTED):
            from .term import close_all

            close_all(f"{sess.id}:")
            if self.app.screen is self:        # the work view steps back first
                self.app.switch_screen(GradingScreen(sess))
            return
        if sess.state == S.ABANDONED:          # ended elsewhere: its lab was removed (lab destroy)
            from .term import close_all

            close_all(f"{sess.id}:")
            if self.app.screen is self:
                self.app.pop_to_home()
                self.app.notify("This exam has ended: its lab was removed.", severity="warning", timeout=10)
            return
        title = f"{sess.exam.upper()} {'EXAM' if sess.mode == 'exam' else 'PRACTICE'} · {len(self.tasks)} tasks"
        done = sum(1 for v in sess.marks.values() if v == "done")
        self.query_one("#exam-title", Static).update(f"{title} · {done} marked done")
        clock = self.query_one("#exam-clock", Static)
        if not sess.duration_s:
            clock.update("untimed")
            return
        rem = sess.remaining()
        if sess.paused:
            clock.update(f"⏸ {fmt_clock(rem)} paused")
            if not isinstance(self.app.screen, PausedScreen):     # paused here or in the Exam Desk
                self.app.push_screen(PausedScreen(sess.id, self.engine))
            return
        clock.update(f"⏱ {fmt_clock(rem)}")
        clock.set_class(rem <= 600, "low")
        clock.set_class(rem <= 120, "critical")
        for m in sorted(sess.warnings_minutes, reverse=True):
            if rem <= m * 60 and m not in self.warned:
                self.warned.add(m)
                self.notify(f"{m} minute{'s' if m != 1 else ''} left.", severity="warning", timeout=10)
                self.app.bell()
        if rem <= 0 and not self.engine.proctor_alive(sess):
            self.engine.lock(sess, reason="time")

    @work(thread=True, exclusive=True, group="nodes")
    def refresh_nodes(self) -> None:
        lab = self.engine.lab(self.sess.exam)
        states = {n: lab.hv.state(lab.vm(n).domain)[0] for n in self.node_names}
        health = read_json(self.sess.dir / "health.json", default={}) or {}
        self.app.call_from_thread(self._show_nodes, states, health)

    def _show_nodes(self, states: dict[str, str], health: dict[str, Any]) -> None:
        bar = Text()
        bar.append("Nodes: ", style="bold")
        for i, n in enumerate(self.node_names):
            st = states.get(n, "?")
            color = {"running": "green", "paused": "yellow", "shut off": "red"}.get(st, "red")
            sel = i == self.node_index
            bar.append(f" {'▸' if sel else ' '}{n} ", style="reverse" if sel else "")
            bar.append(f"● {st}  ", style=color)
        bar.append("   ←/→ select · s SSH · c console · n more", style="dim")
        self.query_one("#node-bar", Static).update(bar)
        problems = [n for n, h in (health.get("nodes") or {}).items() if h.get("grader_access") is False]
        banner = self.query_one("#exam-banner", Static)
        if problems:
            banner.update(f"⚠ The grader can no longer reach {', '.join(problems)}: revert changes to mgmt0, "
                          "the vagrant account, sshd or sudo, or those tasks will score 0.")
        banner.set_class(bool(problems), "show")

    def on_key(self, event) -> None:
        if event.key in ("left", "right") and self.node_names:
            self.node_index = (self.node_index + (1 if event.key == "right" else -1)) % len(self.node_names)
            self.refresh_nodes()

    def _current_task(self) -> dict[str, Any] | None:
        lst = self.query_one("#task-list", ListView)
        if lst.index is None:
            return None
        return self.tasks[lst.index]

    def action_mark(self, kind: str) -> None:
        t = self._current_task()
        if not t:
            return
        key = str(t["number"])
        sess = S.load(self.sess.id)
        sess.marks[key] = "" if sess.marks.get(key) == kind else kind
        sess.save()
        self.sess = sess
        lst = self.query_one("#task-list", ListView)
        item = lst.children[lst.index]
        item.query_one(Label).update(self._task_label(t))

    def action_instructions(self) -> None:
        self.app.push_screen(InstructionsScreen(self.sess, before_start=False))

    def action_node(self) -> None:
        if not self.node_names:
            return
        node = self.node_names[self.node_index]
        lab = self.engine.lab(self.sess.exam)
        state = lab.hv.state(lab.vm(node).domain)[0]

        def chosen(action: str | None) -> None:
            if not action:
                return
            if action in ("ssh", "console"):
                self.open_work(action, node)
            elif action in ("ssh-full", "console-full"):
                self.open_terminal(action.removesuffix("-full"), node)
            elif action == "reset-to-start":
                self.app.push_screen(Confirm(f"Reset {node} to the exam start?",
                                             f"Everything you did on {node} is lost. The clock keeps running.",
                                             yes="Reset node", danger=True),
                                     lambda ok: ok and self.node_op(action, node))
            else:
                self.node_op(action, node)

        self.app.push_screen(NodeMenu(node, state, self.ssh_user(node)), chosen)

    def action_open(self, kind: str) -> None:
        if self.node_names:
            self.open_work(kind, self.node_names[self.node_index])

    def ssh_user(self, node: str) -> str:
        return "student" if self.sess.exam == "rhce" and node == "control" else "root"

    @work(thread=True, group="node-op")
    def node_op(self, action: str, node: str) -> None:
        fn = {"power-on": self.engine.power_on, "reset": self.engine.reset,
              "reset-to-start": self.engine.reset_to_start}[action]
        fn(self.sess, node)
        self.app.call_from_thread(self.notify, f"{node}: {action} done")
        self.refresh_nodes()

    def terminal_command(self, kind: str, node: str) -> tuple[list[str], str, str]:
        """The command line, the hint printed above it, and the work view's title line."""
        lab = self.engine.lab(self.sess.exam)
        v = lab.vm(node)
        if kind == "ssh":
            user = self.ssh_user(node)
            cmd = ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                   "-o", "LogLevel=ERROR", f"{user}@{v.lab_ip}"]
            return cmd, f"SSH to {node} as {user}.", f"{node} · SSH as {user} to {v.lab_ip}"
        hint = f"Serial console of {node}. {self.engine.console_login(self.sess, node)}. Press Enter for a prompt."
        return lab.hv.console_command(v.domain), hint, f"{node} · serial console"

    def open_work(self, kind: str, node: str) -> None:
        """The node's terminal beside the task. It keeps running when you go back to the list."""
        from .term import SESSIONS, TermSession
        from .work import STOPPED, WorkScreen

        key = f"{self.sess.id}:{kind}:{node}"
        session = SESSIONS.get(key)
        cmd, hint, title = self.terminal_command(kind, node)
        if session is None:
            sid, engine = self.sess.id, self.engine

            def size(cols: int, rows: int) -> None:
                try:
                    engine.size_console(S.load(sid), node, cols, rows)
                except Exception:          # a console that can't be sized still works, wrapping at 80
                    pass

            session = SESSIONS[key] = TermSession(
                kind, node, cmd, hint, read_only=lambda: S.load(sid).state in STOPPED,
                on_size=size if kind == "console" else None)
            session.start()
        lst = self.query_one("#task-list", ListView)
        self.app.push_screen(WorkScreen(self.sess, self.tasks, lst.index or 0, self.task_markdown, session,
                                        f"{title} · Ctrl+] task list"))

    def open_terminal(self, kind: str, node: str) -> None:
        """The node's terminal in the whole window, autorelabel suspended until it ends."""
        cmd, hint, _title = self.terminal_command(kind, node)
        hint += " Type 'exit' to return to autorelabel." if kind == "ssh" else " Ctrl+] returns to autorelabel."
        with self.app.suspend():
            print(f"\n\x1b[1;36m{hint}\x1b[0m\n", flush=True)
            subprocess.run(cmd, env=ssh_env())

    def action_check(self, reboot: bool) -> None:
        if not self.practice:
            return
        self.notify("Checking your work" + (" (rebooting the nodes first)…" if reboot else "…"))
        self.run_check(reboot)

    @work(thread=True, exclusive=True, group="check")
    def run_check(self, reboot: bool) -> None:
        res = self.engine.grade(self.sess, official=False, reboot=reboot)
        lines = []
        for t in res["tasks"]:
            ok = t["points"] == t["points_possible"]
            lines.append(f"{'✔' if ok else '✘'} Task {t['number']}: {t['points']:g}/{t['points_possible']}")
            for c in t["post"]:
                if c["status"] != "pass":
                    lines.append(f"     ✘ {c['desc']}  {c['detail'][:100]}")
            for cid in t["not_persistent"]:
                lines.append(f"     ⚠ {cid}: worked before the reboot, not after (not persistent)")
        self.app.call_from_thread(self.app.push_screen, Message("Check results (unofficial)", "\n".join(lines)))

    def action_solution(self) -> None:
        if not self.practice:
            return
        t = self._current_task()
        if t:
            md = self.engine.solutions(self.sess).get(t["number"], "")
            self.app.push_screen(SolutionScreen(t["title"], md))

    def action_submit(self) -> None:
        def go(yes: bool | None) -> None:
            if yes:
                from .term import close_all

                close_all(f"{self.sess.id}:")
                self.engine.submit(self.sess)
                self.app.switch_screen(GradingScreen(S.load(self.sess.id)))
        label = "End the exam now and grade it?" if not self.practice else "Finish this practice session?"
        self.app.push_screen(Confirm(label, "The lab is frozen and every node is rebooted before grading. "
                                            "You cannot continue afterwards.", yes="Submit"), go)

    def action_pause(self) -> None:
        why = self.engine.can_pause(S.load(self.sess.id))
        if why:
            self.notify(why, severity="warning")
            return
        self.notify("Pausing: the clock stops and the nodes are suspended…")
        self.do_pause()

    @work(thread=True, exclusive=True, group="pause")
    def do_pause(self) -> None:
        try:
            self.engine.pause(S.load(self.sess.id))
        except Exception as exc:
            self.app.call_from_thread(self.notify, f"Could not pause: {exc}", severity="error")
            return
        self.app.call_from_thread(self.tick)

    def action_desk(self) -> None:
        from ..dashboard import open_in_browser
        from ..desk import start_in_background

        try:
            desk = start_in_background()
        except OSError as exc:
            self.notify(f"The Exam Desk could not start: {exc}", severity="error")
            return
        opened = open_in_browser(desk.url)
        self.app.push_screen(Message("Exam Desk", (
            f"{'Opened in your browser' if opened else 'Open this address in your browser'}: {desk.url}\n\n"
            f"Type this code there:  {desk.code}\n\n"
            "The tasks, terminals and consoles to every node, and the clock, in one window. Your shells "
            "keep running when you close or reload the tab. The Exam Desk stops when you quit autorelabel; "
            "the exam and the clock don't. You can keep using this screen at the same time.")))

    def action_leave(self) -> None:
        if self.sess.duration_s and self.sess.mode == "exam":
            self.notify("The exam keeps running in the background (the clock is ticking).", severity="warning")
        self.app.pop_screen()


class SolutionScreen(Screen[None]):
    BINDINGS = [("escape", "back", "Back")]

    def __init__(self, title: str, md: str):
        super().__init__()
        self.title_text, self.md = title, md

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Markdown(self.md or "_No solution notes._")
        yield Footer()

    def action_back(self) -> None:
        self.app.pop_screen()


# --------------------------------------------------------------------------- Grading
class GradingScreen(Screen[None]):
    BINDINGS = [("escape", "home", "Home")]

    def __init__(self, sess: S.Session):
        super().__init__()
        self.sess = sess
        self.engine = Engine()

    def compose(self) -> ComposeResult:
        yield Static("Grading", classes="title")
        yield Static("Your exam is locked. Every node is rebooted, then your work is checked.", classes="muted")
        yield Static(id="grade-phase")
        yield ProgressBar(id="grade-bar", total=100, show_eta=False)
        yield Static(id="grade-detail", classes="muted")
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(1.0, self.poll)
        if not self.engine.proctor_alive(self.sess):
            self.grade_inline()

    @work(thread=True, exclusive=True)
    def grade_inline(self) -> None:
        sess = S.load(self.sess.id)
        if sess.state in (S.LOCKED, S.GRADING_INTERRUPTED):
            from ..fsutil import atomic_write_json

            progress = sess.dir / "grading-progress.json"

            def on_event(kind: str, data: dict[str, Any]) -> None:
                atomic_write_json(progress, {"ts": time.time(), "kind": kind, **data})

            try:
                self.engine.grade(sess, on_event)
                atomic_write_json(progress, {"ts": time.time(), "kind": "done"})
            except Exception as exc:
                path = (report.write(f"Grading the {sess.exam.upper()} exam", report.describe(exc), exc=exc,
                                     exam=sess.exam) if report.reportable(exc) else None)
                atomic_write_json(progress, {"ts": time.time(), "kind": "error", "message": report.describe(exc),
                                             "report": str(path) if path else ""})

    def poll(self) -> None:
        sess = S.load(self.sess.id)
        p = read_json(sess.dir / "grading-progress.json", default={}) or {}
        phase = self.query_one("#grade-phase", Static)
        bar = self.query_one("#grade-bar", ProgressBar)
        kind = p.get("kind")
        if kind == "phase":
            phase.update(Text(f"▶ {p.get('label', '')}", style="bold cyan"))
        elif kind == "check":
            bar.update(total=max(1, p.get("total", 1)), progress=p.get("done", 0))
            self.query_one("#grade-detail", Static).update(f"{p.get('phase', '')}: task {p.get('task')} "
                                                           f"· {p.get('check')} → {p.get('status')}")
        elif kind == "reboot":
            self.query_one("#grade-detail", Static).update(f"{p.get('node')}: {p.get('stage')} "
                                                           f"{p.get('message', '')}")
        elif kind == "error":
            msg = Text(f"✘ Grading stopped: {p.get('message')}. It will resume where it stopped "
                       "when you open this screen again.", style="red")
            if p.get("report"):
                msg.append("\n\n" + report.notice(Path(p["report"])), style="cyan")
            phase.update(msg)
        if sess.state == S.GRADED:
            self.app.switch_screen(ResultsScreen(sess))

    def action_home(self) -> None:
        self.notify("Grading continues in the background.")
        self.app.pop_screen()


# --------------------------------------------------------------------------- Results
class ResultsScreen(Screen[None]):
    """The score of a graded exam, with the two ways on: retake the same exam from its start, or
    continue it from where it was submitted. Every grading of the session stays readable (g)."""

    BINDINGS = [("escape", "home", "Home"), ("t", "retake", "Retake same exam"),
                ("c", "continue_exam", "Continue from submission"), ("g", "gradings", "Grading history"),
                ("v", "solution", "Solution")]

    def __init__(self, sess: S.Session, grading: int | None = None):
        super().__init__()
        self.sess = sess
        self.engine = Engine()
        self.history = all_gradings(sess)
        chosen = next((g for g in self.history if g["number"] == grading), None) if grading else None
        chosen = chosen or (self.history[-1] if self.history else {"number": 1, "results": {}, "current": True})
        self.grading = chosen
        self.results = chosen["results"]
        self.solutions = self.engine.solutions(sess)
        self.continue_why = "Checking whether the lab still holds your submission…"

    def compose(self) -> ComposeResult:
        r = self.results
        passed = r.get("passed")
        yield Static(f"{r.get('scaled_score', 0):.0f} / {r.get('total_points', 300)}   "
                     f"{'PASS' if passed else 'FAIL'}  (pass mark {r.get('pass_mark', 210)})",
                     id="score", classes="pass" if passed else "fail")
        yield Static(self._history_line(), id="gradings-line")
        with Horizontal(id="results-actions"):
            yield Button("Retake same exam (t)", id="retake", variant="primary")
            yield Button("Continue from submission (c)", id="continue", disabled=True)
            yield Button("Grading history (g)", id="gradings", disabled=len(self.history) < 2)
        yield Static(self.continue_why, id="continue-why", classes="muted")
        yield Static(id="breakdown", classes="panel")
        with Horizontal(id="results-body"):
            yield ListView(id="results-tasks")
            with VerticalScroll(id="results-detail"):
                yield Markdown(id="results-md")
        yield Footer()

    def _history_line(self) -> Text:
        t = Text()
        n, total = self.grading["number"], len(self.history)
        if total < 2:
            t.append("Grading 1 of 1", style="bold")
            t.append("  ·  graded once. Continue and submit again to grade it again; every grading is kept.",
                     style="dim")
            return t
        t.append(f"Grading {n} of {total}", style="bold")
        t.append("" if self.grading.get("current") else "  (an earlier grading)", style="yellow")
        t.append("   ")
        for g in self.history:
            res = g["results"]
            mark = "✔" if res.get("passed") else "✘"
            when = time.strftime("%d %b %H:%M", time.localtime(res.get("graded_at", 0)))
            style = "bold reverse" if g["number"] == n else ("green" if res.get("passed") else "red")
            t.append(f" #{g['number']} {res.get('scaled_score', 0):.0f} {mark} {when} ", style=style)
            t.append(" ")
        return t

    def on_mount(self) -> None:
        self.check_continue()
        r = self.results
        b = Text()
        b.append("By difficulty: ", style="bold")
        for d in ("easy", "medium", "hard"):
            v = r.get("by_difficulty", {}).get(d)
            if v:
                b.append(f"{d} {v['points']:g}/{v['possible']:g}   ", style=BADGE[d][1])
        b.append("\nBy domain: ", style="bold")
        for dom, v in r.get("by_domain", {}).items():
            b.append(f"{dom} {v['points']:g}/{v['possible']:g}  ")
        if r.get("incidents"):
            b.append("\nIncidents: ", style="bold red")
            for inc in r["incidents"]:
                b.append(f"\n  {inc['node']}: {inc['message']}", style="red")
        self.query_one("#breakdown", Static).update(b)
        lst = self.query_one("#results-tasks", ListView)
        for t in r.get("tasks", []):
            full = t["points"] == t["points_possible"]
            sym, color = ("✔", "green") if full else (("◐", "yellow") if t["points"] else ("✘", "red"))
            label = Text()
            label.append(f"{sym} ", style=color)
            label.append(f"{t['number']:2}. {fit(t['title'], 34)}  ")
            label.append(f"{t['points']:g}/{t['points_possible']}", style=color)
            lst.append(ListItem(Label(label), id=f"r{t['number']}"))
        lst.index = 0
        lst.focus()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.item is None:
            return
        number = int(event.item.id[1:])
        t = next(x for x in self.results["tasks"] if x["number"] == number)
        md = [f"## Task {number}: {t['title']}",
              f"*{t['difficulty']} · {t['points']:g} of {t['points_possible']} points*", ""]
        for c in t["post"]:
            if c["status"] == "n/a":          # doesn't apply to that host
                continue
            sym = {"pass": "✔", "fail": "✘", "error": "!", "unreachable": "⨯"}[c["status"]]
            line = f"- {sym} {c['desc']}"
            if c.get("guard"):
                line += " *(guard: must not break; scores once the task's own work does)*"
            if c["id"] in t["not_persistent"]:
                line += " **(worked before the reboot, not after: not persistent)**"
            if c["status"] != "pass" and c.get("detail"):
                line += f"  \n  `{c['detail'][:160]}`"
            md.append(line)
        md += ["", "---", "", "*Press **v** for the full solution.*"]
        self.query_one("#results-md", Markdown).update("\n".join(md))

    def action_solution(self) -> None:
        lst = self.query_one("#results-tasks", ListView)
        if lst.index is None:
            return
        t = self.results["tasks"][lst.index]
        self.app.push_screen(SolutionScreen(t["title"], self.solutions.get(t["number"], "")))

    @work(thread=True, exclusive=True, group="continue-check")
    def check_continue(self) -> None:
        try:
            why = self.engine.can_continue(S.load(self.sess.id))
        except Exception as exc:          # the hypervisor could not be asked: say so, don't crash
            why = f"Could not check the lab: {exc}"
        self.app.call_from_thread(self._show_continue, why)

    def _show_continue(self, why: str) -> None:
        self.continue_why = why
        left = S.load(self.sess.id).remaining()
        self.query_one("#continue", Button).disabled = bool(why)
        self.query_one("#continue-why", Static).update(
            why or (f"Continue: the lab goes back to exactly how you submitted it, with {_hms(left)} left "
                    "on the clock. Retake: the same tasks from the exam's starting point."
                    if self.sess.duration_s else
                    "Continue: the lab goes back to exactly how you submitted it. Retake: the same tasks "
                    "from the starting point."))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        {"retake": self.action_retake, "continue": self.action_continue_exam,
         "gradings": self.action_gradings}[event.button.id or ""]()

    def action_retake(self) -> None:
        self.app.push_screen(Confirm(
            "Retake the same exam?",
            "The same tasks, from the exam's starting point, with the full time. Your work on the lab "
            "is gone, and so is the chance to continue this exam from where you submitted it. "
            "Its gradings stay in your history.", yes="Retake"),
            lambda yes: yes and self.app.retake(self.sess))

    def action_continue_exam(self) -> None:
        if self.continue_why:
            self.notify(self.continue_why, severity="warning")
            return
        sess = S.load(self.sess.id)
        clock = f" with {_hms(sess.remaining())} left" if sess.duration_s else ""
        self.app.push_screen(Confirm(
            "Continue the exam?",
            "Every node goes back to exactly how it was when you submitted: files, services and running "
            f"programs. The clock runs again{clock}. This grading is kept in the grading history, and "
            "submitting again grades your work again.", yes="Continue"),
            lambda yes: yes and self.app.continue_exam(sess))

    def action_gradings(self) -> None:
        if len(self.history) < 2:
            self.notify("This exam has been graded once.")
            return
        choices = [(f"g{g['number']}", f"#{g['number']}  {g['results'].get('scaled_score', 0):.0f}"
                    f"{' (latest)' if g.get('current') else ''}",
                    "primary" if g["number"] == self.grading["number"] else "default") for g in self.history]

        def show(choice: str | None) -> None:
            if choice:
                self.app.switch_screen(ResultsScreen(self.sess, int(choice[1:])))

        self.app.push_screen(Choice("Grading history", "Each grading of this exam: the first when you "
                                    "submitted, another each time you continued and submitted again. "
                                    "Pick one to see its checks.", choices), show)

    def action_home(self) -> None:
        self.app.pop_to_home()


def _hms(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


# --------------------------------------------------------------------------- Practice
DIFFICULTY_RANK = {"easy": 0, "medium": 1, "hard": 2}


def gate_note(task: Any, prereqs: list[str]) -> tuple[str, str]:
    """For a task that holds up others (see Task.gate): a short mark for the list and the full
    reason. Every other task stands on its own."""
    node, gate = task.node, task.gate
    if gate is None:
        return "", (f"On {node}. Stands on its own: it needs no other task, and no other task needs it.")
    later = f"Picked with other {node} tasks, it comes first: "
    if gate == 0:
        return (f"⚑ {node} starts unbootable",
                f"{node} starts in emergency mode until you repair it. {later}they need {node} running.")
    if gate == 1:
        return (f"⚑ {node}'s root password starts unknown",
                f"You can't log in to {node} until you reset its root password. {later}they need the login.")
    if gate == 2:
        return (f"⚑ {node} starts off the network",
                f"{node} can't be reached over SSH until you fix it from its console. {later}"
                "they need it on the network.")
    if task.anchor in prereqs:
        return ("⚑ the other tasks build on it",
                "The other tasks build on this one. Not picked, it is done for you; picked, it comes first.")
    return ("⚑ software tasks need it",
            "Picked, the nodes start without repositories, and it comes before the tasks that install "
            "software. Not picked, the repositories already work.")


class PracticeList(OptionList):
    """The bank's tasks under their domains. Space ticks a task; Enter starts the practice."""

    BINDINGS = [Binding("space", "tick", "Tick", show=False),
                Binding("enter", "screen.start", "Start", show=False)]

    def __init__(self, groups: list[tuple[str, list[tuple[Any, str]]]], **kwargs: Any):
        self.ticked: list[str] = []
        self.marks: dict[str, str] = {}
        self.tasks: dict[str, Any] = {}
        options: list[Option] = []
        for title, tasks in groups:
            options.append(Option(Text(title, style="bold"), disabled=True))
            for task, mark in tasks:
                self.tasks[task.id], self.marks[task.id] = task, mark
                options.append(Option(self._prompt(task.id), id=task.id))
        super().__init__(*options, **kwargs)

    @property
    def selected(self) -> list[str]:
        return list(self.ticked)

    def _prompt(self, task_id: str) -> Text:
        t = self.tasks[task_id]
        text = Text()
        text.append("☑ " if task_id in self.ticked else "☐ ", style="bold green" if task_id in self.ticked else "")
        text.append(t.title)
        name, color = BADGE[t.difficulty]
        text.append(f"  {name}", style=color)
        if mark := self.marks[task_id]:
            text.append(f"  {mark}", style="yellow")
        return text

    def highlighted_task(self) -> Any:
        if self.highlighted is None:
            return None
        option = self.get_option_at_index(self.highlighted)
        return self.tasks.get(option.id or "")

    def action_tick(self) -> None:
        task = self.highlighted_task()
        if task is None:
            return
        if task.id in self.ticked:
            self.ticked.remove(task.id)
        else:
            self.ticked.append(task.id)
        self.replace_option_prompt(task.id, self._prompt(task.id))


class PracticePicker(Screen[None]):
    DEFAULT_CSS = """
    #practice-list { height: 1fr; }
    #practice-note { height: 2; padding: 0 2; }
    """
    BINDINGS = [("escape", "back", "Back"), ("enter", "start", "Start")]

    def __init__(self, exam: str = "rhcsa"):
        super().__init__()
        self.exam = exam

    def compose(self) -> ComposeResult:
        from ..bank import load_bank

        bank = load_bank(self.exam)
        prereqs = bank.blueprint.practice_prereqs
        # The reason under the list, worked out once: arrow keys only look it up.
        self.notes = {t.id: f"{t.title}: {gate_note(t, prereqs)[1]}" for t in bank.tasks.values()}
        yield Static(f"{self.exam.upper()} practice: choose tasks (space to tick several, Enter to start)",
                     classes="title")
        yield Static("Untimed. You can check your work at any time (k) and after a reboot (r), and read the "
                     "solution (v). Tasks are grouped by exam objective. ⚑ marks a task that holds up others: "
                     "picked together, it comes first. Every other task stands on its own.", classes="muted")
        groups = []
        for domain in bank.objectives.domains:
            tasks = sorted((t for t in bank.tasks.values() if t.domain == domain.id),
                           key=lambda t: (t.gate is None, DIFFICULTY_RANK[t.difficulty], t.title))
            if tasks:
                groups.append((domain.title, [(t, gate_note(t, prereqs)[0]) for t in tasks]))
        yield PracticeList(groups, id="practice-list")
        yield Static(id="practice-note", classes="muted")
        with Horizontal(id="form-buttons"):
            yield Button("Start practice", id="start", variant="primary")
            yield Button("Back", id="back")
        yield Footer()

    def on_mount(self) -> None:
        lst = self.query_one(PracticeList)
        lst.highlighted = 1                       # the first task, under the first domain's title
        lst.focus()

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if (note := self.notes.get(event.option.id or "")) is not None:
            self.query_one("#practice-note", Static).update(note)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start":
            self.action_start()
        else:
            self.app.pop_screen()

    def action_start(self) -> None:
        """The ticked tasks, or with none ticked, the highlighted one."""
        lst = self.query_one(PracticeList)
        chosen = lst.selected
        if not chosen and (task := lst.highlighted_task()) is not None:
            chosen = [task.id]
        if not chosen:
            self.notify("Tick at least one task (space).", severity="warning")
            return
        if len(chosen) > 10:
            self.notify("Pick at most 10 tasks per practice session.", severity="warning")
            return
        self.app.start_practice(chosen, self.exam)

    def action_back(self) -> None:
        self.app.pop_screen()
