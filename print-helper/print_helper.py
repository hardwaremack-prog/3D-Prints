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

Start it with start-print-helper.bat. Settings are saved in settings.json
next to this file.
"""
import html, io, json, os, socket, ssl, ftplib, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8800
SITE = "https://hardwaremack-prog.github.io/3D-Prints/"
HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "settings.json")
DEFAULTS = {"printer_ip": "", "access_code": "", "serial": "", "one_tap": False}
LOG = []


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
    print(msg, flush=True)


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
"""


def page(title, body):
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class="w">
<h1>A1 mini <span>Print Helper</span></h1><p class="sub">Sends files from your 3D Prints page to the printer over Wi-Fi.</p>
<nav><a class="btn ghost" href="/">Prints</a><a class="btn ghost" href="/settings">Settings</a><a class="btn ghost" href="{SITE}" target="_blank">3D Prints page</a></nav>
{body}</div></body></html>"""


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


if __name__ == "__main__":
    ip = lan_ip()
    print(f"\nA1 mini Print Helper is running.\nOn your iPhone (same Wi-Fi) open:  http://{ip}:{PORT}\n"
          f"Leave this window open. Close it to stop the helper.\n", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
