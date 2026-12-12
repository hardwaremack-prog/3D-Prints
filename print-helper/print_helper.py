"""
A1 mini Print Helper
--------------------
Runs on your Windows PC. Open it from your iPhone (same Wi-Fi) and tap
"Send to printer": the helper downloads the ready-to-print file from your
3D-Prints page and copies it onto the printer's SD card over Wi-Fi.

Normal mode (Bambu Handy keeps working): the file lands on the SD card,
then you start it on the printer screen or in Handy (printer storage).

One-tap mode (only if the printer is in LAN Only + Developer Mode): the
helper also tells the printer to start the print.

Start it from the "Print Helper" shortcut: it opens the Print Helper window
(version, iPhone address, activity, Update button). Settings are saved in
settings.json next to this file and are kept when it updates itself.
"""
import html, io, json, os, socket, ssl, ftplib, subprocess, sys, threading, time, urllib.parse, urllib.request, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "2.0.0"
PORT = 8800
SITE = "https://hardwaremack-prog.github.io/3D-Prints/"
HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "settings.json")
DEFAULTS = {"printer_ip": "", "access_code": "", "serial": "", "one_tap": False}
LOG = []
LOGFILE = os.path.join(HERE, "helper.log")


def load():
    try:
        with open(SETTINGS) as f:
            return {**DEFAULTS, **json.load(f)}
    except Exception:
        return dict(DEFAULTS)


def save(s):
    with open(SETTINGS, "w") as f:
        json.dump(s, f, indent=2)


def log(msg):
    LOG.insert(0, time.strftime("%H:%M:%S ") + msg)
    del LOG[30:]
    try:
        print(msg, flush=True)
    except Exception:
        pass
    try:
        if os.path.exists(LOGFILE) and os.path.getsize(LOGFILE) > 200_000:
            os.replace(LOGFILE, LOGFILE + ".old")
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d ") + LOG[0] + "\n")
    except Exception:
        pass


# ---------- version + self-update ----------
def vtuple(v):
    return tuple(int(x) for x in str(v).split(".") if x.isdigit())


def latest_version():
    """Newest version published on the 3D Prints site: {"version", "notes"}."""
    with urllib.request.urlopen(f"{SITE}print-helper/version.json?t={int(time.time())}", timeout=15) as r:
        return json.load(r)


def update_available():
    try:
        info = latest_version()
    except Exception as e:
        return None, f"Couldn't check for updates ({e})."
    if vtuple(info.get("version", "0")) > vtuple(VERSION):
        return info, f"Version {info['version']} is available."
    return None, f"You have the newest version ({VERSION})."


RESTART = threading.Event()        # set after an update; the app restarts itself


def apply_update():
    """Download the newest helper, keep settings.json, swap the files in."""
    log("Downloading the newest Print Helper")
    with urllib.request.urlopen(f"{SITE}Print-Helper.zip?t={int(time.time())}", timeout=60) as r:
        data = r.read()
    z = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in z.namelist() if not n.endswith("/")]
    if "print_helper.py" not in names:
        raise RuntimeError("The download didn't contain the Print Helper.")
    new_src = z.read("print_helper.py")
    compile(new_src, "print_helper.py", "exec")          # never install a broken file
    for n in names:
        base = os.path.basename(n)
        if not base or base in ("settings.json", "helper.log") or n != base:
            continue
        tmp = os.path.join(HERE, base + ".new")
        with open(tmp, "wb") as f:
            f.write(z.read(n))
        os.replace(tmp, os.path.join(HERE, base))
    log("Updated. Restarting the Print Helper")
    threading.Timer(1.5, RESTART.set).start()     # let the iPhone page get its answer first


def restart_self():
    exe = sys.executable
    if os.name == "nt":
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(w):
            exe = w
        flags = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([exe, os.path.join(HERE, "print_helper.py"), "--after-update"], cwd=HERE, creationflags=flags)
    else:
        subprocess.Popen([exe, os.path.join(HERE, "print_helper.py"), "--after-update"], cwd=HERE, start_new_session=True)


# ---------- printer: FTPS (implicit TLS on port 990) ----------
class ImplicitFTP_TLS(ftplib.FTP_TLS):
    """Bambu printers use implicit FTPS: TLS starts as soon as you connect."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._sock = None

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


def printer_ctx():
    # The printer uses its own self-signed certificate, so it can't be verified.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def printer_ftp(s, timeout=30):
    ftp = ImplicitFTP_TLS(context=printer_ctx())
    ftp.connect(s["printer_ip"], 990, timeout=timeout)
    ftp.login("bblp", s["access_code"])
    ftp.prot_p()
    return ftp


def printer_size(s, name):
    """Size of a file on the printer's SD card, or None if it isn't there."""
    ftp = printer_ftp(s, 15)
    try:
        ftp.voidcmd("TYPE I")
        return ftp.size(name)
    except ftplib.error_perm:
        return None
    finally:
        try: ftp.quit()
        except Exception: pass


def upload(s, name, data):
    # Not ftplib's storbinary(): it ends the encrypted upload with a TLS shutdown
    # and waits for the printer to answer it. Bambu printers never answer, so the
    # upload "fails" with "The read operation timed out" after the file is sent.
    ftp = printer_ftp(s)
    try:
        ftp.voidcmd("TYPE I")
        conn = ftp.transfercmd(f"STOR {name}")
        try:
            view = memoryview(data)
            for i in range(0, len(data), 65536):
                conn.sendall(view[i:i + 65536])
            # Say "done sending", then wait for the printer to close its side so no
            # data is lost (closing hard can reset the link before it all arrives).
            # Send TLS "end of file" without waiting for the printer's reply to it
            # (non-blocking: the reply Bambu never sends would raise WantRead).
            conn.setblocking(False)
            try:
                conn.unwrap()
            except (ssl.SSLWantReadError, ssl.SSLWantWriteError, ssl.SSLError, OSError):
                pass
            conn.settimeout(5)
            try: socket.socket.shutdown(conn, socket.SHUT_WR)
            except OSError: pass
            try:
                while conn.recv(4096):
                    pass
            except (socket.timeout, TimeoutError, ssl.SSLError, OSError):
                pass
        finally:
            conn.close()
        try:
            ftp.voidresp()                     # "226 Transfer complete"
            return
        except (socket.timeout, TimeoutError, ssl.SSLError, OSError):
            pass                               # printer went quiet: check the file below
    finally:
        try: ftp.quit()
        except Exception: pass
    time.sleep(2)
    got = printer_size(s, name)
    if got != len(data):
        raise RuntimeError(f"The printer stopped answering and only has {got or 0} of {len(data)} bytes. Try again.")


def start_print(s, name):
    import paho.mqtt.client as mqtt          # only needed for one-tap mode
    payload = {"print": {
        "sequence_id": "0", "command": "project_file", "param": "Metadata/plate_1.gcode",
        "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0",
        "subtask_name": name.replace(".gcode.3mf", ""), "url": f"ftp:///{name}",
        "md5": "", "timelapse": True, "bed_type": "auto", "bed_levelling": True,
        "flow_cali": False, "vibration_cali": True, "layer_inspect": False, "use_ams": False}}
    serial = s["serial"].strip().upper()           # topics are case-sensitive; iPhones often type lowercase
    if not serial:
        raise RuntimeError("Print now needs the printer's serial number. Add it in Settings (printer screen: Settings > Device).")
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.username_pw_set("bblp", s["access_code"])
    c.tls_set_context(printer_ctx())
    ready, heard, result = threading.Event(), threading.Event(), {}
    def on_connect(client, userdata, flags, reason, props=None):
        result["rc"] = reason
        if not getattr(reason, "is_failure", False):
            client.subscribe(f"device/{serial}/report", qos=0)
        ready.set()
    def on_message(client, userdata, msg):
        try:
            pr = json.loads(msg.payload).get("print", {})
        except Exception:
            pr = {}
        result["heard"] = True
        if pr.get("command") == "project_file" and pr.get("result"):
            result["answer"] = pr
            heard.set()
    c.on_connect = on_connect
    c.on_message = on_message
    try:
        c.connect(s["printer_ip"], 8883, 30)
    except OSError as e:
        raise RuntimeError(f"Couldn't reach the printer to start the print ({e}). Check that LAN Only Mode and Developer Mode are on.")
    c.loop_start()
    try:
        if not ready.wait(15):
            raise RuntimeError("The printer didn't answer the print command. Is Developer Mode on (Settings > LAN Only Mode)?")
        if getattr(result["rc"], "is_failure", False) or result["rc"] != 0:
            raise RuntimeError(f"The printer refused the print command ({result['rc']}). Check the access code and that Developer Mode is on.")
        time.sleep(0.5)
        c.publish(f"device/{serial}/request", json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}), qos=0)
        info = c.publish(f"device/{serial}/request", json.dumps(payload), qos=1)
        info.wait_for_publish(10)
        if not info.is_published():
            raise RuntimeError("The print command didn't go through. Check the serial number in Settings.")
        heard.wait(15)
        ans = result.get("answer")
        if ans and str(ans.get("result")).lower() not in ("success", "ok"):
            why = ans.get("reason") or ans.get("result")
            raise RuntimeError(f"The printer said no to the print ({why}). Check the plate is clear and the printer is idle.")
        if not result.get("heard"):
            raise RuntimeError(f"The printer never answered on serial {serial}. Check the serial number in Settings "
                               "(printer screen: Settings > Device > Printer SN) and that Developer Mode is on.")
    finally:
        c.loop_stop()
        c.disconnect()


def send(url, name, print_now=False):
    s = load()
    if not s["printer_ip"] or not s["access_code"]:
        raise RuntimeError("Set the printer's IP address and access code on the Settings page first.")
    if not name.endswith(".gcode.3mf"):
        raise RuntimeError("Only ready-to-print .gcode.3mf files can go straight to the printer.")
    log(f"Downloading {name}")
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    log(f"Copying {name} to the printer ({len(data)//1024} KB)")
    upload(s, name, data)
    if print_now or s["one_tap"]:
        log(f"Starting {name}")
        start_print(s, name)
        return "started"
    return "copied"


# ---------- pages ----------
CSS = """
:root{--bg:#f4f1ea;--panel:#fffdf8;--ink:#1f1d1a;--muted:#6b665d;--line:#e2dccf;--accent:#e2572b;--good:#2f8f5b;--bad:#c0392b}
@media (prefers-color-scheme:dark){:root{--bg:#16150f;--panel:#201e18;--ink:#f1ede4;--muted:#a49d8f;--line:#34312a;--accent:#ff7a4a;--good:#5fca8c;--bad:#ff7b6b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 -apple-system,system-ui,sans-serif}
.w{max-width:560px;margin:0 auto;padding:20px 16px 48px}h1{font-size:26px;margin:0 0 4px}h1 span{color:var(--accent)}
.sub{color:var(--muted);margin:0 0 18px;font-size:15px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;margin:0 0 12px}
.card h3{margin:0 0 2px;font-size:18px}.card small{color:var(--muted)}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 0;border-top:1px dashed var(--line)}
.row:first-of-type{border-top:0}
.row>span:last-child{display:flex;gap:6px;flex-shrink:0}
a.btn,button{display:inline-block;border:0;border-radius:10px;padding:11px 14px;font:inherit;font-size:15px;font-weight:600;text-decoration:none;background:var(--accent);color:#fff;cursor:pointer;white-space:nowrap}
a.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
label{display:block;font-size:14px;color:var(--muted);margin:12px 0 4px}
input[type=text],input[type=password]{width:100%;font:inherit;padding:10px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.ok{color:var(--good);font-weight:600}.err{color:var(--bad);font-weight:600}
.log{font:12px/1.5 ui-monospace,monospace;color:var(--muted);white-space:pre-wrap}
nav{display:flex;gap:8px;margin:0 0 16px}
.foot{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}.foot a{color:inherit}
"""


def page(title, body):
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class="w">
<h1>A1 mini <span>Print Helper</span></h1><p class="sub">Sends files from your 3D Prints page to the printer over Wi-Fi.</p>
<nav><a class="btn ghost" href="/">Prints</a><a class="btn ghost" href="/settings">Settings</a><a class="btn ghost" href="{SITE}" target="_blank">3D Prints page</a></nav>
{body}<p class="foot">Print Helper {VERSION} · <a href="/update">Check for updates</a></p></div></body></html>"""


def home():
    s = load()
    warn = "" if s["printer_ip"] and s["access_code"] else '<div class="card"><span class="err">Set up the printer first:</span> open <a href="/settings">Settings</a>.</div>'
    try:
        with urllib.request.urlopen(SITE + "projects.json", timeout=20) as r:
            data = json.load(r)
    except Exception as e:
        return page("Prints", warn + f'<div class="card err">Couldn\'t load your 3D Prints list: {html.escape(str(e))}</div>')
    out = [warn, '<div class="card"><small><b>Print now</b> copies the file and starts printing. '
           '<b>Send</b> only puts it on the SD card. Make sure the plate is clear first.</small></div>']
    for p in data["projects"]:
        rows = []
        for pl in p.get("plates", []):
            for kind, path in (pl.get("sd") or {}).items():
                name = path.split("/")[-1]
                q = urllib.parse.urlencode({"url": SITE + path, "name": name})
                rows.append(f'<div class="row"><span>{html.escape(pl["label"])} <small>· {html.escape(kind)}</small></span>'
                            f'<span><a class="btn ghost" href="/send?{q}">Send</a> '
                            f'<a class="btn" href="/send?{q}&amp;print=1">Print now</a></span></div>')
        if rows:
            out.append(f'<div class="card"><h3>{html.escape(p["name"])}</h3>{"".join(rows)}</div>')
    out.append('<div class="card"><small>Parts without a Send button need slicing in Bambu Studio first.</small></div>')
    return page("Prints", "".join(out))


def settings_page(msg=""):
    s = load()
    chk = "checked" if s["one_tap"] else ""
    return page("Settings", f"""{msg}<form class="card" method="post" action="/settings">
<label>Printer IP address <small>(printer screen: Settings → WLAN)</small></label>
<input type="text" name="printer_ip" value="{html.escape(s['printer_ip'])}" placeholder="192.168.1.50" inputmode="decimal">
<label>Access code <small>(printer screen: Settings → WLAN, 8 characters)</small></label>
<input type="password" name="access_code" value="{html.escape(s['access_code'])}" autocomplete="off">
<label>Serial number <small>(needed for Print now; printer screen: Settings → Device)</small></label>
<input type="text" name="serial" value="{html.escape(s['serial'])}" autocapitalize="characters" autocorrect="off" spellcheck="false" style="text-transform:uppercase">
<label><input type="checkbox" name="one_tap" {chk}> Always print: make every Send start printing too.</label>
<div class="card"><small>Print now needs the printer in LAN Only + Developer Mode (Settings → LAN Only Mode), which turns off Bambu Handy.</small></div>
<p><button type="submit">Save</button> <a class="btn ghost" href="/test">Test connection</a></p></form>
<div class="card"><small>Settings are saved only on this PC, in settings.json.</small></div>""")


class H(BaseHTTPRequestHandler):
    def _send(self, body, code=200):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/":
            return self._send(home())
        if u.path == "/settings":
            return self._send(settings_page())
        if u.path == "/test":
            s = load()
            try:
                ftp = printer_ftp(s, 15)
                n = len(ftp.nlst())
                ftp.quit()
                msg = f'<div class="card ok">Connected to the printer. Its SD card has {n} items.</div>'
            except Exception as e:
                msg = f'<div class="card"><span class="err">Couldn\'t reach the printer:</span> {html.escape(str(e))}</div>'
            return self._send(settings_page(msg))
        if u.path == "/update":
            info, msg = update_available()
            if info:
                notes = f'<p>{html.escape(info.get("notes", ""))}</p>' if info.get("notes") else ""
                body = (f'<div class="card"><h3 class="ok">{html.escape(msg)}</h3><p>You have {VERSION}.</p>{notes}'
                        '<form method="post" action="/update"><button type="submit">Update now</button></form>'
                        '<small>Your printer settings are kept. The helper restarts by itself.</small></div>')
            else:
                body = f'<div class="card"><h3>{html.escape(msg)}</h3></div>'
            return self._send(page("Update", body))
        if u.path == "/send":
            url, name = q.get("url", ""), q.get("name", "")
            if not url.startswith(SITE) or "/" in name or "\\" in name:
                return self._send(page("Send", '<div class="card err">That file isn\'t from your 3D Prints page.</div>'), 400)
            try:
                result = send(url, name, q.get("print") == "1")
                if result == "started":
                    body = f'<div class="card"><h3 class="ok">Printing {html.escape(name)}</h3><p>Printing has started. Watch the printer screen.</p></div>'
                else:
                    pq = urllib.parse.urlencode({"name": name})
                    body = (f'<div class="card"><h3 class="ok">Sent {html.escape(name)}</h3><p>It\'s on the printer\'s SD card.</p>'
                            f'<p><a class="btn" href="/print?{pq}">Print now</a></p>'
                            '<small>Or start it on the printer screen (SD card files).</small></div>')
            except Exception as e:
                log(f"Failed: {e}")
                body = f'<div class="card"><h3 class="err">Didn\'t send</h3><p>{html.escape(str(e))}</p></div>'
            body += '<div class="card"><div class="log">' + html.escape("\n".join(LOG[:8])) + "</div></div>"
            return self._send(page("Send", body))
        if u.path == "/print":
            name = q.get("name", "")
            if not name.endswith(".gcode.3mf") or "/" in name or "\\" in name:
                return self._send(page("Print", '<div class="card err">That isn\'t a ready-to-print file.</div>'), 400)
            try:
                log(f"Starting {name}")
                start_print(load(), name)
                body = f'<div class="card"><h3 class="ok">Printing {html.escape(name)}</h3><p>Printing has started. Watch the printer screen.</p></div>'
            except Exception as e:
                log(f"Failed: {e}")
                body = f'<div class="card"><h3 class="err">Didn\'t start</h3><p>{html.escape(str(e))}</p></div>'
            body += '<div class="card"><div class="log">' + html.escape("\n".join(LOG[:8])) + "</div></div>"
            return self._send(page("Print", body))
        self._send(page("Not found", '<div class="card">Not found.</div>'), 404)

    def do_POST(self):
        if self.path == "/update":
            try:
                apply_update()
                body = ('<div class="card"><h3 class="ok">Updated</h3><p>The helper is restarting. This page reloads in a few seconds.</p></div>'
                        '<script>setTimeout(()=>location.href="/",8000)</script>')
            except Exception as e:
                log(f"Update failed: {e}")
                body = f'<div class="card"><h3 class="err">Update failed</h3><p>{html.escape(str(e))}</p></div>'
            return self._send(page("Update", body))
        if self.path != "/settings":
            return self._send("", 404)
        n = int(self.headers.get("Content-Length", 0))
        f = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode()))
        s = load()
        s.update(printer_ip=f.get("printer_ip", "").strip(), access_code=f.get("access_code", "").strip(),
                 serial=f.get("serial", "").strip().upper(), one_tap=("one_tap" in f))
        save(s)
        self._send(settings_page('<div class="card ok">Saved.</div>'))


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect(("8.8.8.8", 80))
            return so.getsockname()[0]
    except Exception:
        return "this-pc"


# ---------- the app window ----------
def run_gui(server, ip):
    import tkinter as tk
    from tkinter import ttk, messagebox
    import webbrowser

    url = f"http://{ip}:{PORT}"
    BG, PANEL, INK, MUTED, LINE, ACCENT, GOOD, BAD = "#f4f1ea", "#fffdf8", "#1f1d1a", "#6b665d", "#e2dccf", "#e2572b", "#2f8f5b", "#c0392b"
    root = tk.Tk()
    root.title(f"A1 mini Print Helper {VERSION}")
    root.configure(bg=BG)
    root.geometry("520x600")
    root.minsize(440, 480)
    F = "Segoe UI" if os.name == "nt" else "Helvetica"
    st = ttk.Style(root)
    try: st.theme_use("clam")
    except Exception: pass
    st.configure("A.TButton", font=(F, 10, "bold"), foreground="#fff", background=ACCENT, borderwidth=0, padding=(12, 7))
    st.map("A.TButton", background=[("active", "#c94820"), ("disabled", "#d9b7a8")])
    st.configure("G.TButton", font=(F, 10), foreground=INK, background=PANEL, bordercolor=LINE, borderwidth=1, padding=(12, 7))
    st.map("G.TButton", background=[("active", "#efe9dc")])

    def card(parent, **kw):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1, **kw)
        f.pack(fill="x", padx=16, pady=(0, 10))
        return f

    head = tk.Frame(root, bg=BG); head.pack(fill="x", padx=16, pady=(14, 10))
    tk.Label(head, text="A1 mini ", font=(F, 18, "bold"), fg=INK, bg=BG).pack(side="left")
    tk.Label(head, text="Print Helper", font=(F, 18, "bold"), fg=ACCENT, bg=BG).pack(side="left")
    tk.Label(head, text=f"v{VERSION}", font=(F, 10), fg=MUTED, bg=BG).pack(side="right", anchor="s", pady=(0, 4))

    # status + iPhone address
    c1 = card(root)
    status = tk.Label(c1, text="● Running", font=(F, 11, "bold"), fg=GOOD, bg=PANEL)
    status.pack(anchor="w", padx=12, pady=(10, 0))
    tk.Label(c1, text="On your iPhone (same Wi-Fi) open:", font=(F, 10), fg=MUTED, bg=PANEL).pack(anchor="w", padx=12, pady=(4, 0))
    tk.Label(c1, text=url, font=(F, 15, "bold"), fg=INK, bg=PANEL).pack(anchor="w", padx=12)
    b1 = tk.Frame(c1, bg=PANEL); b1.pack(anchor="w", padx=12, pady=(6, 12))
    def copy():
        root.clipboard_clear(); root.clipboard_append(url); copy_btn.configure(text="Copied")
        root.after(1500, lambda: copy_btn.configure(text="Copy address"))
    copy_btn = ttk.Button(b1, text="Copy address", style="G.TButton", command=copy); copy_btn.pack(side="left")
    ttk.Button(b1, text="Open Prints", style="A.TButton", command=lambda: webbrowser.open(f"http://localhost:{PORT}/")).pack(side="left", padx=6)
    ttk.Button(b1, text="Settings", style="G.TButton", command=lambda: webbrowser.open(f"http://localhost:{PORT}/settings")).pack(side="left")

    # printer summary
    c2 = card(root)
    printer = tk.Label(c2, text="", font=(F, 10), fg=INK, bg=PANEL, justify="left", anchor="w")
    printer.pack(fill="x", padx=12, pady=10)
    def refresh_printer():
        s = load()
        if s["printer_ip"] and s["access_code"]:
            t = f"Printer: {s['printer_ip']}"
            t += f"   ·   Serial: {s['serial'] or 'not set (needed for Print now)'}"
        else:
            t = "Printer not set up yet. Click Settings."
        printer.configure(text=t, fg=INK if s["printer_ip"] else BAD)

    # update
    c3 = card(root)
    up_row = tk.Frame(c3, bg=PANEL); up_row.pack(fill="x", padx=12, pady=10)
    up_msg = tk.Label(up_row, text="Checking for updates…", font=(F, 10), fg=MUTED, bg=PANEL, anchor="w", justify="left", wraplength=300)
    up_msg.pack(side="left", fill="x", expand=True)
    up_btn = ttk.Button(up_row, text="Check for updates", style="G.TButton")
    up_btn.pack(side="right")
    state = {"info": None}

    def check(quiet=False):
        up_btn.state(["disabled"]); up_msg.configure(text="Checking for updates…", fg=MUTED)
        def work():
            info, msg = update_available()
            def done():
                state["info"] = info
                up_btn.state(["!disabled"])
                if info:
                    notes = f"\n{info['notes']}" if info.get("notes") else ""
                    up_msg.configure(text=msg + notes, fg=ACCENT)
                    up_btn.configure(text=f"Update to {info['version']}", style="A.TButton")
                else:
                    up_msg.configure(text=msg, fg=MUTED)
                    up_btn.configure(text="Check for updates", style="G.TButton")
            root.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    def do_update():
        up_btn.state(["disabled"]); up_msg.configure(text="Updating…", fg=MUTED)
        def work():
            try:
                apply_update()
            except Exception as e:
                log(f"Update failed: {e}")
                root.after(0, lambda: (up_msg.configure(text=f"Update failed: {e}", fg=BAD), up_btn.state(["!disabled"])))
        threading.Thread(target=work, daemon=True).start()

    up_btn.configure(command=lambda: do_update() if state["info"] else check())

    # activity
    tk.Label(root, text="Activity", font=(F, 10, "bold"), fg=MUTED, bg=BG).pack(anchor="w", padx=18)
    c4 = tk.Frame(root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
    c4.pack(fill="both", expand=True, padx=16, pady=(2, 8))
    act = tk.Text(c4, font=("Consolas" if os.name == "nt" else "Courier", 9), fg=INK, bg=PANEL, bd=0, wrap="word",
                  height=8, padx=10, pady=8, state="disabled")
    act.pack(fill="both", expand=True)
    tk.Label(root, text="Leave this window open (you can minimize it). Closing it stops the helper.",
             font=(F, 9), fg=MUTED, bg=BG).pack(pady=(0, 10))

    shown = {"log": None}
    def tick():
        if RESTART.is_set():
            status.configure(text="● Restarting with the new version…", fg=ACCENT)
            root.update_idletasks()
            server.shutdown(); server.server_close()
            restart_self()
            root.destroy(); os._exit(0)
        cur = "\n".join(LOG) or "Nothing yet. Send a print from your iPhone and it shows up here."
        if cur != shown["log"]:
            shown["log"] = cur
            act.configure(state="normal"); act.delete("1.0", "end"); act.insert("1.0", cur); act.configure(state="disabled")
        refresh_printer()
        root.after(800, tick)

    def on_close():
        if messagebox.askokcancel("Stop the Print Helper?", "Closing this window stops the Print Helper, so your iPhone can't send prints until you start it again."):
            server.shutdown(); root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    if "--after-update" in sys.argv:
        log(f"Updated to version {VERSION}")
    tick()
    root.after(1200, lambda: check(quiet=True))
    root.mainloop()


def relaunch_without_console():
    """Old shortcuts start python.exe (with a black console window). Re-open with pythonw.exe."""
    if os.name != "nt" or "--console" in sys.argv or "--no-relaunch" in sys.argv:
        return False
    exe = sys.executable
    if os.path.basename(exe).lower() != "python.exe":
        return False
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if not os.path.exists(w):
        return False
    try:
        import tkinter  # noqa: F401  (only switch if the window can open)
    except Exception:
        return False
    subprocess.Popen([w, os.path.abspath(__file__), "--no-relaunch"] + [a for a in sys.argv[1:] if a != "--no-relaunch"],
                     cwd=HERE, creationflags=0x00000008 | 0x00000200)
    return True


def main():
    if relaunch_without_console():
        return
    ip = lan_ip()
    try:
        server = ThreadingHTTPServer(("0.0.0.0", PORT), H)
    except OSError:
        msg = f"The Print Helper is already running (port {PORT} is in use).\nOn your iPhone open http://{ip}:{PORT}"
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk(); r.withdraw(); messagebox.showinfo("A1 mini Print Helper", msg); r.destroy()
        except Exception:
            print(msg)
        return
    log(f"Print Helper {VERSION} started. iPhone address: http://{ip}:{PORT}")
    use_gui = "--console" not in sys.argv
    if use_gui:
        try:
            import tkinter  # noqa: F401
        except Exception:
            use_gui = False
    if use_gui:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        run_gui(server, ip)
        return
    print(f"\nA1 mini Print Helper {VERSION} is running.\nOn your iPhone (same Wi-Fi) open:  http://{ip}:{PORT}\n"
          f"Leave this window open. Close it to stop the helper.\n", flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    while not RESTART.wait(1):
        pass
    server.shutdown(); server.server_close()
    restart_self()


if __name__ == "__main__":
    main()
