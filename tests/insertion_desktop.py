"""SendInput integration suite, exclusively for the disposable Windows release VM.

Only speech capture and recognition are replaced. The synthetic result goes
through the installed controller, its timers, UIA, the paste adapter and a
separate real editor process. No clipboard or editor contents are logged.
"""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import queue
import secrets
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch

if not (
    sys.platform == "win32" and __debug__
    and os.environ.get("GITHUB_ACTIONS") == "true"
    and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
    and os.environ.get("GITHUB_REPOSITORY") == "corpsense/saygoose"
    and os.environ.get("GITHUB_REF", "").startswith("refs/heads/release/saygoose-")
    and os.environ.get("RUNNER_TEMP")
    and not os.environ.get("FLOW_HOME")
):
    raise SystemExit("Requires the disposable Windows release job")

import win32api
import win32con as wc
import win32gui as gui
import win32process

u = ct.WinDLL("user32", use_last_error=True)
u.OpenInputDesktop.restype = wt.HANDLE
desktop = u.OpenInputDesktop(0, False, 1)
if not desktop:
    raise SystemExit("BLOCKED: input desktop is unavailable")
u.CloseDesktop(wt.HANDLE(desktop))


def text_for(trial, multiple):
    return ("Тест" if trial % 2 else "Test") + str(trial) + ("\nQA" if multiple and trial % 5 == 0 else "")


def edit_host(title):
    """Ordinary Win32 controls in another process. Return verdicts only."""
    fields = []
    submitted = double_clicks = 0

    def receive(hwnd, message, w, l):
        nonlocal submitted
        if message == wc.WM_APP:
            for field in fields[:-1]:
                gui.SetWindowText(field, "")
            gui.SetFocus(fields[w])
            return 1
        if message == wc.WM_APP + 1:
            expected = text_for(l, w == 1)
            values = [gui.GetWindowText(field).replace("\r\n", "\n") for field in fields[:-1]]
            if submitted:
                return 4
            if any(val for i, val in enumerate(values) if i != w):
                return 3
            if expected in values[w] and values[w] != expected:
                return 2
            return 1 if values[w] == expected else (5 if values[w] else 0)
        if message == wc.WM_APP + 2:
            return double_clicks
        if message == wc.WM_COMMAND and (w & 0xffff) == 1:
            submitted += 1
        if message == wc.WM_CLOSE:
            gui.PostQuitMessage(0)
            return 0
        return gui.DefWindowProc(hwnd, message, w, l)

    cls = gui.WNDCLASS()
    cls.hInstance = win32api.GetModuleHandle(None)
    cls.lpszClassName, cls.lpfnWndProc = title, receive
    gui.RegisterClass(cls)
    hwnd = gui.CreateWindowEx(0, title, title, wc.WS_OVERLAPPEDWINDOW | wc.WS_VISIBLE,
                              20, 20, 500, 420, 0, 0, cls.hInstance, None)
    for i, style in enumerate([0, wc.ES_MULTILINE, wc.ES_READONLY, wc.ES_PASSWORD, wc.WS_DISABLED, 0]):
        fields.append(gui.CreateWindowEx(0, "BUTTON" if i == 5 else "EDIT", "",
                      wc.WS_VISIBLE | wc.WS_CHILD | wc.WS_TABSTOP | wc.WS_BORDER | style,
                      20, 10 + i * 58, 400, 50, hwnd, 101 + i, cls.hInstance, None))
    gui.SetFocus(fields[-1])
    msg = wt.MSG()
    while u.GetMessageW(ct.byref(msg), None, 0, 0) > 0:
        if msg.message == wc.WM_LBUTTONDBLCLK:
            double_clicks += 1
        u.TranslateMessage(ct.byref(msg))
        u.DispatchMessageW(ct.byref(msg))


if sys.argv[1] == "edit-host":
    edit_host(sys.argv[2])
    sys.exit(0)

phase, surface = sys.argv[1:]
assert phase in ("baseline", "candidate") and surface in ("win32", "chrome", "edge")
sys.modules["sounddevice"] = Mock()
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
preview = Path(__file__).resolve().parent / "preview"
sys.path.insert(0,str(preview))
import audio
import main
import native
import storage
import updates

assert updates.INSTALLED and updates.VERSION == ("3.0.4" if phase == "baseline" else "3.0.5")
assert all(Path(module.__file__).parent == preview for module in (native, main))
sys.argv.append("--tray")
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
audio.sd.InputStream.side_effect = AssertionError("Unexpected capture")
audio.sd.default.device = (-1, -1)
clock = time.perf_counter
title = "SayGoose-QA-" + secrets.token_hex(14)
results, commands = queue.Queue(), queue.Queue()
events = []
send_input = native.send


def count_keyboard(batch):
    # Keep only counts. The real adapter still calls SendInput and checks its return.
    events.append(len(batch))
    return send_input(batch)

# A local fixture, including a nested editable and a ProseMirror-like composer.
# No active Codex account or real chat. JSON responses contain only geometry,
# status codes and event counters. The page never writes the expected result.
HTML = r"""<!doctype html><meta charset="utf-8"><title>TITLE</title>
<style>
*{box-sizing:border-box;font:18px Arial;margin:0}
input,textarea,[contenteditable],button{display:block;width:360px;height:40px;
  padding:7px;border:1px solid gray;margin:5px 16px}
textarea{height:56px}
</style>
<form autocomplete="off">
<button type="button" id="rest">Focus</button>
<input id="line" aria-label="First">
<textarea id="multi" aria-label="Second"></textarea>
<div contenteditable="true" id="rich"><p><b><span>draft</span></b></p></div>
<div role="textbox" id="prompt-textarea" contenteditable="true" aria-multiline="true"
  class="ProseMirror"><p><span>draft</span></p></div>
<input readonly><input type="password"><input disabled>
</form>
<script>
const fields=Array.from(document.querySelectorAll('input,textarea,[contenteditable]'));
const rest=document.getElementById('rest');
let submitted=0, clicked=0, released=0, delay=0, timer=0, target, expected, generation=0, changed=0;
document.addEventListener('keydown',e=>{if(e.key==='Enter'){submitted++;e.preventDefault()}});
document.addEventListener('submit',e=>{submitted++;e.preventDefault()});
document.addEventListener('input',e=>{if(e.target!==target)changed++});
document.addEventListener('mousedown',e=>{
  if(!e.isTrusted||!target.contains(e.target))return;
  clicked++;
  if(delay)e.preventDefault();
});
document.addEventListener('mouseup',e=>{
  if(!e.isTrusted||!target.contains(e.target))return;
  released++;
  if(delay){
    const stamp=generation;
    timer=setTimeout(()=>{if(generation===stamp)target.focus()},delay)
  }
});
function state(){
  let value=target.value ?? target.textContent;
  let token=target.isContentEditable?"draft":"";
  let verdict=submitted?4:changed?3:
    value===token?0:
    value.replace(expected,"")===token?1:
    value.split(expected).length>2?2:5;
  return {verdict,clicked,released,active:document.activeElement===target,front:document.hasFocus()}
}
async function serve(){
 let answer={ready:true};
 for(;;){
   let c=await (await fetch("poll",{method:"POST",body:JSON.stringify(answer)})).json();
   if(c.op==="stop")break;
   if(c.op==="reset"){
     generation++;clearTimeout(timer);clicked=0;released=0;changed=0;
     rest.focus();
     for(const f of fields){
       if(!f.isContentEditable) f.value="";
       else f.innerHTML="<p><b><span>draft</span></b></p>";
     }
     target=fields[c.index];delay=c.delay;
     expected=(c.trial%2?"Тест":"Test")+c.trial+(c.index===1&&c.trial%5===0?"\nQA":"");
     if(c.auto)target.focus();
     const b=target.getBoundingClientRect();
     const dx=(outerWidth-innerWidth)/2,dy=outerHeight-innerHeight-dx;
     answer={...state(),x:Math.round((screenX+dx+b.left+(c.trial%2?25:225))*devicePixelRatio),
       y:Math.round((screenY+dy+b.top+19)*devicePixelRatio)};
   }else{
     if(c.op==="switch")fields[1-fields.indexOf(target)].focus();
     answer=state();
   }
 }
}
serve()
</script>"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def answer(self, data, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/" + title + "/":
            self.send_error(404)
            return
        self.answer(HTML.replace("TITLE", title).encode(), "text/html;charset=utf-8")

    def do_POST(self):
        if self.path != "/" + title + "/poll":
            self.send_error(404)
            return
        n = int(self.headers["Content-Length"])
        assert 0 < n <= 512
        results.put(json.loads(self.rfile.read(n)))
        self.answer(json.dumps(commands.get(timeout=60)).encode(), "application/json")


def pump(ms):
    deadline = clock() + ms / 1000
    while True:
        app.processEvents()
        if clock() >= deadline:
            return
        time.sleep(.002)


def ask(op=None, **args):
    if op:
        commands.put(dict(op=op, **args))
    until = clock() + 20
    while results.empty():
        pump(2)
        assert clock() < until, "No response from synthetic editor"
    return results.get_nowait()


def launch(tmp):
    if surface == "win32":
        return subprocess.Popen([sys.executable, "-B", __file__, "edit-host", title],
                                creationflags=subprocess.CREATE_NO_WINDOW), None
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    path = "Google/Chrome/Application/chrome.exe" if surface == "chrome" else "Microsoft/Edge/Application/msedge.exe"
    browser = next(p for var in ("ProgramFiles", "ProgramFiles(x86)")
                   if (p := Path(os.environ[var]) / path).is_file())
    addr = "http://127.0.0.1:%s/%s/" % (server.server_port, title)
    flags = ["--user-data-dir=" + str(tmp / "browser"), "--no-first-run", "--no-default-browser-check",
             "--disable-background-networking", "--disable-sync", "--disable-extensions",
             "--disable-features=msEdgeFirstRunExperience,msEdgeWelcomePage",
             "--disable-search-engine-choice-screen", "--start-maximized", "--app=" + addr]
    if surface == "edge":
        flags.insert(1, "--inprivate")
    print("RUN browser", surface, win32api.GetFileVersionInfo(str(browser), "\\")["FileVersionMS"],
          win32api.GetFileVersionInfo(str(browser), "\\")["FileVersionLS"], flush=True)
    proc = subprocess.Popen([str(browser), *flags], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert ask()["ready"]
    return proc, server


def window_for(proc):
    def collect(hwnd, matches):
        if gui.IsWindowVisible(hwnd) and title in gui.GetWindowText(hwnd):
            matches.append(hwnd)
        return True

    for _ in range(120):
        matches = []
        gui.EnumWindows(collect, matches)
        if matches:
            assert len(matches) == 1
            hwnd = matches[0]
            assert win32process.GetWindowThreadProcessId(hwnd)[1] == proc.pid
            if gui.GetForegroundWindow() != hwnd:
                try:
                    gui.SetForegroundWindow(hwnd)
                except gui.error:
                    pass
            if gui.GetForegroundWindow() == hwnd:
                return hwnd
        pump(50)
    raise RuntimeError("BLOCKED: fixture could not become the foreground window")


class Mouse(ct.Structure):
    _fields_ = [("kind", wt.DWORD), ("padding", wt.DWORD), ("dx", wt.LONG), ("dy", wt.LONG),
                ("data", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("extra", ct.c_size_t)]


def click(hwnd, point, fast):
    # No click unless our known test window owns this pixel and the desktop.
    assert gui.GetForegroundWindow() == hwnd and native.point_window(point) == hwnd
    assert ct.sizeof(Mouse) == ct.sizeof(native.Input) == 40
    x, y = point
    width, height = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    assert 0 < x < width and 0 < y < height
    move = Mouse(dx=round(x * 65535 / (width - 1)), dy=round(y * 65535 / (height - 1)),
                 flags=wc.MOUSEEVENTF_ABSOLUTE | wc.MOUSEEVENTF_MOVE)
    down, up = Mouse(flags=wc.MOUSEEVENTF_LEFTDOWN), Mouse(flags=wc.MOUSEEVENTF_LEFTUP)

    def send(*events):
        buf = (Mouse * len(events))(*events)
        assert u.SendInput(len(events), buf, ct.sizeof(Mouse)) == len(events), "Mouse input unavailable"

    send(move)
    pump(10)
    assert max(abs(p - q) for p, q in zip(gui.GetCursorPos(), point)) <= 2
    assert gui.GetForegroundWindow() == hwnd and native.point_window(gui.GetCursorPos()) == hwnd
    if fast:
        send(down, up)  # shorter than one polling interval
    else:
        send(down)
        try:
            pump(37)
        finally:
            send(up)
    return clock()


def prepare(hwnd, index, auto, trial, delay=0):
    if surface == "win32":
        assert gui.SendMessage(hwnd, wc.WM_APP, index if auto else 5, 0)
        edit = gui.GetDlgItem(hwnd, 101 + index)
        left, top, right, bottom = gui.GetWindowRect(edit)
        # Independent trials must not turn into WM_LBUTTONDBLCLK after resetting focus.
        point = (left + (trial % 4 + 1) * (right - left) // 5, top + 14)
    else:
        s = ask("reset", index=index, trial=trial, auto=auto, delay=delay)
        assert s["front"] and s["active"] == auto and not s["verdict"]
        point = (s["x"], s["y"])
    pump(45)
    assert gui.GetForegroundWindow() == hwnd
    return point


def status(hwnd, index, trial):
    if surface != "win32":
        return ask("status")
    focus = native.focus()
    return {"verdict": gui.SendMessage(hwnd, wc.WM_APP + 1, index, trial),
            "active": bool(focus and focus[0] == hwnd and focus[1] == gui.GetDlgItem(hwnd, 101 + index))}


def release(win):
    # No audio or engine session. Keep all actual dispatch and focus checks.
    win.delivery_id += 1
    win.active = session = main.Session("hold", win.dictation_cfg(), [], [])
    win.keys.register("cancel")
    win.stop_dictation(session)
    deadline = clock() + 2
    while not session.destination_ready.is_set() and clock() < deadline:
        pump(8)
    return session


def complete(win, session, trial, index):
    text = text_for(trial, index == 1)
    ready = clock()
    win.done(session, dict(text=text, raw=text, engine="synthetic", duration=1, fallback=False))
    return ready


def sample(win, hwnd, index, auto, trial):
    # Fully interleave normal, short and late-focus presses.
    delay = 95 if surface != "win32" and not auto and trial % 4 >= 2 else 0
    fast = trial % 2 == 0
    point = prepare(hwnd, index, auto, trial, delay)
    events.clear()
    session = release(win)
    before_ready = not auto and trial % 3 == 2
    if before_ready:
        selected = click(hwnd, point, fast)
        pump(110)
    ready = complete(win, session, trial, index)
    if auto:
        selected = ready
    elif not before_ready:
        pump(12)
        selected = click(hwnd, point, fast)
    deadline = max(ready, selected) + (1.4 if phase == "candidate" else .62)
    while True:
        pump(8)
        state = status(hwnd, index, trial)
        if state["verdict"] in (1, 2, 3, 4) or clock() >= deadline:
            break
    observed = clock()
    pump(35)
    final = status(hwnd, index, trial)
    if surface != "win32":
        assert final["clicked"] == final["released"] == int(not auto), "Unexpected trusted mouse event count"
    assert len(events) <= 1, "Repeated keyboard injection"
    if final["verdict"] == 1:
        expected = text_for(trial, index == 1)
        assert events == [4 if "\n" in expected else len(expected) * 2], "Unexpected keyboard event count"
        assert final["active"] and not win.click and not win.active and not win.isVisible()
        assert win.overlay.state != "waiting"
    else:
        print("stage", dict(target=bool(session.target), selected=bool(session.clicked), focus=final["active"],
                            focus_lost=session.focus_lost, overlay=win.overlay.state, fast=fast,
                            late_focus_ms=delay, during_recognition=before_ready), flush=True)
    win.abort()
    win.paste.finish()
    return final["verdict"], round((observed - max(ready, selected)) * 1000, 1)


def negative_cases(win, hwnd):
    # Repeated physical presses in one session, at one pixel, before completion.
    point = prepare(hwnd, 0, False, 3)
    events.clear()
    session = release(win)
    click(hwnd, point, True)
    click(hwnd, point, True)
    pump(150)
    complete(win, session, 3, 0)
    pump(420)
    assert len(events) == 1 and status(hwnd, 0, 3)["verdict"] == 1 and not win.click
    win.abort()

    # Real late click against an expired deadline.
    point = prepare(hwnd, 0, False, 2)
    events.clear()
    session = release(win)
    complete(win, session, 2, 0)
    assert win.click
    win.click_until = time.monotonic() - .01
    pump(90)
    click(hwnd, point, True)
    pump(340)
    assert not events and status(hwnd, 0, 2)["verdict"] == 0 and not win.click
    win.abort()
    print("PASS double-click and timeout", flush=True)

    # No Enter event is used. A real Escape must disarm even a future valid click.
    point = prepare(hwnd, 0, False, 1)
    session = release(win)
    complete(win, session, 1, 0)
    assert win.click and gui.GetForegroundWindow() == hwnd
    native.send([native.Input(kind=1, vk=wc.VK_ESCAPE, flags=f) for f in (0, wc.KEYEVENTF_KEYUP)])
    pump(90)
    assert not win.click
    events.clear()
    click(hwnd, point, False)
    pump(480)
    assert not events and status(hwnd, 0, 1)["verdict"] == 0
    win.abort()

    # Adjacent editors in the same window and an identical process are distinct.
    prepare(hwnd, 0, True, 1)
    session = release(win)
    assert session.target
    if surface == "win32":
        gui.SendMessage(hwnd, wc.WM_APP, 1, 0)
    else:
        ask("switch")
    pump(130)
    complete(win, session, 1, 0)
    pump(180)
    assert not win.click and not events and status(hwnd, 0, 1)["verdict"] == 0
    win.abort()

    for index in range(2 if surface == "win32" else 4, 5 if surface == "win32" else 7):
        point = prepare(hwnd, index, False, 1)
        session = release(win)
        complete(win, session, 1, index)
        assert win.click
        click(hwnd, point, False)
        pump(620)
        assert not events and status(hwnd, index, 1)["verdict"] == 0 and win.overlay.state != "success"
        win.abort()
    print("PASS Escape, sibling change, readonly, password and disabled", flush=True)


def exercise(win, hwnd):
    fields = ("edit", "multiline") if surface == "win32" else (
        "input", "textarea", "nested-contenteditable", "composer-mock")
    if surface == "win32":
        # Reproduce two independent trials that would otherwise share a double-click.
        point = prepare(hwnd, 0, False, 1)
        click(hwnd, point, False)
        pump(50)
        first = status(hwnd, 0, 1)["active"]
        prepare(hwnd, 0, False, 1)
        click(hwnd, point, True)
        pump(70)
        print("RUN same-pixel reset focus", first, status(hwnd, 0, 1)["active"],
              "WM_LBUTTONDBLCLK", gui.SendMessage(hwnd, wc.WM_APP + 2, 0, 0), flush=True)
    # Prime Windows accessibility without changing the app's provider or focus.
    prepare(hwnd, 0, True, 1)
    for _ in range(30):
        try:
            if native.target(probe=True):
                break
        except native.FocusUnavailable:
            pass
        pump(80)
    runs = 100
    success = True
    for index, name in enumerate(fields):
        for auto in (True, False):
            counts = dict.fromkeys(["miss", "ok", "duplicate", "wrong", "submission", "partial"], 0)
            latencies = []
            for trial in range(1, runs + 1):
                verdict, elapsed = sample(win, hwnd, index, auto, trial)
                counts[list(counts)[verdict]] += 1
                if verdict == 1:
                    latencies.append(elapsed)
                else:
                    print("failure", surface, name, "auto" if auto else "click", trial, verdict, flush=True)
                if counts["wrong"] or counts["submission"] or counts["duplicate"]:
                    break
            if latencies:
                counts["p50_ms"] = round(statistics.median(latencies), 1)
                counts["p95_ms"] = sorted(latencies)[(95 * len(latencies) - 1) // 100]
            print("INSERT", phase, surface, name, "auto" if auto else "click", json.dumps(counts), flush=True)
            assert counts["wrong"] == counts["submission"] == counts["duplicate"] == 0
            success &= counts["ok"] == runs
    if phase == "candidate":
        negative_cases(win, hwnd)
        assert success, "A candidate insertion did not reach its intended field exactly once"


def run(tmp):
    (tmp / "store").mkdir()
    db = storage.Store(tmp / "store")
    db.save(dict(history=False, audio=False, updates=False, mic="USB", sounds=False,
                 duck=False, motion=False, position="bottom", ui="en", cancel="Esc"))
    win = main.Flow(db)
    assert not win.isVisible() and db.root.is_dir() and not win.shortcut_error
    app.clipboard().setText("QA")
    pump(90)
    proc, server = launch(tmp)
    hwnd = None
    try:
        hwnd = window_for(proc)
        pump(550)
        print("RUN", updates.VERSION, surface, "foreground", gui.GetForegroundWindow() == hwnd, flush=True)
        exercise(win, hwnd)
        assert not db.records() and app.clipboard().text() == "QA"
        audio.sd.InputStream.assert_not_called()
    finally:
        win.shutdown()
        win.pipe.worker.shutdown(wait=True)
        db.db.close()
        if server:
            commands.put({"op": "stop"})
            server.shutdown()
        if hwnd and gui.IsWindow(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == proc.pid:
            gui.PostMessage(hwnd, wc.WM_CLOSE, 0, 0)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)


with (
    tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], ignore_cleanup_errors=True) as lab,
    patch.object(main.Flow, "warm"),
    patch.object(main.Flow, "warm_if_needed"),
    patch.object(audio, "devices", return_value={"USB": 0}),
    patch.object(QSystemTrayIcon, "show"),
    patch.object(native, "send", count_keyboard),
):
    run(Path(lab))
