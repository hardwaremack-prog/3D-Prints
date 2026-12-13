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

VERSION = "2.5.0"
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


STATE_TEXT = {"IDLE": "Idle", "PREPARE": "Getting ready (heating and leveling)", "SLICING": "Getting the file ready",
              "RUNNING": "Printing", "PAUSE": "Paused", "FINISH": "Finished", "FAILED": "Failed"}


class PrinterLink:
    """MQTT connection to the printer (needs LAN Only + Developer Mode). Keeps the latest printer status."""
    def __init__(self, s):
        import paho.mqtt.client as mqtt
        self.serial = s["serial"].strip().upper()           # topics are case-sensitive; iPhones often type lowercase
        if not self.serial:
            raise RuntimeError("This needs the printer's serial number. Add it in Settings (printer screen: Settings > Device).")
        self.state, self.answer = {}, None
        self.ready, self.heard, self.answered, self.changed = (threading.Event() for _ in range(4))
        c = self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c.username_pw_set("bblp", s["access_code"])
        c.tls_set_context(printer_ctx())
        def on_connect(client, userdata, flags, reason, props=None):
            self.rc = reason
            if not getattr(reason, "is_failure", False):
                client.subscribe(f"device/{self.serial}/report", qos=0)
            self.ready.set()
        def on_message(client, userdata, msg):
            try:
                pr = json.loads(msg.payload).get("print", {})
            except Exception:
                pr = {}
            self.heard.set()
            if pr.get("command") == "project_file" and pr.get("result"):
                self.answer = pr; self.answered.set()
            elif pr.get("command") in ("push_status", None):
                self.state.update({k: v for k, v in pr.items() if k != "command"})
                self.changed.set()
        c.on_connect, c.on_message = on_connect, on_message
        try:
            c.connect(s["printer_ip"], 8883, 30)
        except OSError as e:
            raise RuntimeError(f"Couldn't reach the printer ({e}). Check that LAN Only Mode and Developer Mode are on.")
        c.loop_start()
        if not self.ready.wait(15):
            self.close()
            raise RuntimeError("The printer didn't answer. Is Developer Mode on (Settings > LAN Only Mode)?")
        if getattr(self.rc, "is_failure", False) or self.rc != 0:
            self.close()
            raise RuntimeError(f"The printer refused the connection ({self.rc}). Check the access code and that Developer Mode is on.")
        time.sleep(0.3)

    def request(self, obj, qos=0):
        return self.c.publish(f"device/{self.serial}/request", json.dumps(obj), qos=qos)

    def pushall(self):
        self.request({"pushing": {"sequence_id": "0", "command": "pushall"}})

    def wait_state(self, timeout):
        end = time.time() + timeout
        while "gcode_state" not in self.state and time.time() < end:
            self.changed.wait(0.5); self.changed.clear()
        return dict(self.state)

    def close(self):
        try: self.c.loop_stop(); self.c.disconnect()
        except Exception: pass

    def never_heard(self):
        return RuntimeError(f"The printer never answered on serial {self.serial}. Check the serial number in Settings "
                            "(printer screen: Settings > Device > Printer SN) and that Developer Mode is on.")


def printer_status(s, timeout=8):
    if STATUS.get("ok") and time.time() - STATUS.get("time", 0) < 20:
        return dict(STATUS["raw"])                  # the monitor is connected: use its fresh status
    link = PrinterLink(s)
    try:
        link.pushall()
        st = link.wait_state(timeout)
        if not link.heard.is_set():
            raise link.never_heard()
        return st
    finally:
        link.close()


def describe(st):
    """One line like: Printing Star-Topper · 34% · 52 min left · layer 40 of 210"""
    state = st.get("gcode_state", "")
    parts = [STATE_TEXT.get(state, state.title() or "Unknown")]
    name = st.get("subtask_name")
    if name and state not in ("IDLE", ""):
        parts[0] += f" {name}"
    if state in ("RUNNING", "PAUSE", "PREPARE"):
        if st.get("mc_percent") not in (None, ""):
            parts.append(f"{st['mc_percent']}%")
        rem = st.get("mc_remaining_time")
        if rem not in (None, "", 0):
            h, m = divmod(int(rem), 60)
            parts.append((f"{h} h {m} min" if h else f"{m} min") + " left")
        if st.get("total_layer_num"):
            parts.append(f"layer {st.get('layer_num', 0)} of {st['total_layer_num']}")
    return " · ".join(parts)


def start_print(s, name):
    """Start a file that is on the SD card, then wait until the printer reports it is really printing.
    Returns the printer status, with "confirmed" True/False."""
    task = name.replace(".gcode.3mf", "")
    payload = {"print": {
        "sequence_id": "0", "command": "project_file", "param": "Metadata/plate_1.gcode",
        "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0",
        "subtask_name": task, "url": f"ftp:///{name}",
        "md5": "", "timelapse": False, "bed_type": "auto", "bed_levelling": True,
        "flow_cali": True, "vibration_cali": True, "layer_inspect": False, "use_ams": False}}
    link = PrinterLink(s)
    try:
        link.pushall()
        before = link.wait_state(5)
        if before.get("gcode_state") in ("RUNNING", "PREPARE", "PAUSE"):
            raise RuntimeError(f"The printer is busy: {describe(before)}. Wait for it to finish first.")
        info = link.request(payload, qos=1)
        info.wait_for_publish(10)
        if not info.is_published():
            raise RuntimeError("The print command didn't go through. Check the serial number in Settings.")
        link.answered.wait(15)
        ans = link.answer
        if ans and str(ans.get("result")).lower() not in ("success", "ok"):
            why = ans.get("reason") or ans.get("result")
            raise RuntimeError(f"The printer said no to the print ({why}). Check the plate is clear and the printer is idle.")
        if not link.heard.is_set():
            raise link.never_heard()
        # verification: the printer itself must report this job getting ready or printing
        log(f"Waiting for the printer to confirm {task}")
        end = time.time() + 60
        while time.time() < end:
            st = link.state
            if st.get("gcode_state") in ("PREPARE", "RUNNING", "SLICING") and st.get("subtask_name", task) == task:
                log(f"Confirmed: {describe(st)}")
                return {**st, "confirmed": True}
            if st.get("gcode_state") == "FAILED" and st.get("subtask_name") == task:
                raise RuntimeError(f"The printer started and then stopped with an error (code {st.get('print_error', '?')}). Check the printer screen.")
            link.changed.wait(2); link.changed.clear()
            if int(end - time.time()) % 10 == 0:
                link.pushall()
        log("The printer accepted the job but hasn't reported printing yet")
        return {**link.state, "confirmed": False}
    finally:
        link.close()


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
    t0 = time.time()
    upload(s, name, data)
    log(f"Copied {name} to the SD card ({time.time() - t0:.0f} s)")
    if print_now or s["one_tap"]:
        log(f"Starting {name}")
        return start_print(s, name)
    return "copied"


# ---------- print queue ----------
QUEUE_FILE = os.path.join(HERE, "queue.json")
QLOCK = threading.RLock()


def _qload():
    try:
        with open(QUEUE_FILE) as f:
            q = json.load(f)
        for it in q:          # a copy interrupted by a restart can't be trusted
            if it.get("state") == "copying":
                it["state"], it["error"] = "failed", "The helper restarted while copying. Tap Retry."
        return q
    except Exception:
        return []


QUEUE = _qload()


def _qsave():
    tmp = QUEUE_FILE + ".new"
    with open(tmp, "w") as f:
        json.dump(QUEUE, f, indent=1)
    os.replace(tmp, QUEUE_FILE)


def _nice(name):
    return name.replace(".gcode.3mf", "")


def _qcopy(item):
    try:
        s = load()
        if not s["printer_ip"] or not s["access_code"]:
            raise RuntimeError("Set the printer's IP address and access code on the Settings page first.")
        with urllib.request.urlopen(item["url"], timeout=120) as r:
            data = r.read()
        log(f"Queue: copying {item['name']} to the printer ({len(data)//1024} KB)")
        upload(s, item["name"], data)
        with QLOCK:
            item["state"], item["error"] = "ready", ""
            _qsave()
        log(f"Queue: {_nice(item['name'])} is on the SD card and waiting")
    except Exception as e:
        with QLOCK:
            item["state"], item["error"] = "failed", str(e)
            _qsave()
        log(f"Queue: couldn't copy {item['name']} ({e})")


def queue_add(name, label="", url=None):
    """Add a part. With a url it is copied to the SD card in the background; without, it is already there."""
    if not name.endswith(".gcode.3mf") or "/" in name or "\\" in name:
        raise RuntimeError("Only ready-to-print .gcode.3mf files can be queued.")
    if url and not url.startswith(SITE):
        raise RuntimeError("That file isn't from your 3D Prints page.")
    with QLOCK:
        for it in QUEUE:      # a double tap or a reload must not queue it twice
            if it["name"] == name and time.time() - it["added"] < 60:
                return it
        it = {"id": os.urandom(4).hex(), "name": name, "label": label or _nice(name), "url": url or "",
              "state": "copying" if url else "ready", "error": "", "added": time.time()}
        QUEUE.append(it)
        _qsave()
    log(f"Queue: added {it['label']} (#{len(QUEUE)})")
    if url:
        threading.Thread(target=_qcopy, args=(it,), daemon=True).start()
    return it


def queue_find(qid):
    return next((it for it in QUEUE if it["id"] == qid), None)


def queue_remove(qid):
    with QLOCK:
        it = queue_find(qid)
        if it:
            QUEUE.remove(it); _qsave()


def queue_move(qid, step):
    with QLOCK:
        it = queue_find(qid)
        if not it:
            return
        i = QUEUE.index(it); j = max(0, min(len(QUEUE) - 1, i + step))
        QUEUE.insert(j, QUEUE.pop(i)); _qsave()


def queue_retry(qid):
    with QLOCK:
        it = queue_find(qid)
        if not it or it["state"] != "failed":
            return
        if it["url"]:
            it["state"], it["error"] = "copying", ""
            _qsave()
            threading.Thread(target=_qcopy, args=(it,), daemon=True).start()
        else:
            it["state"], it["error"] = "ready", ""
            _qsave()


def queue_next_ready():
    with QLOCK:
        return next((it for it in QUEUE if it["state"] == "ready"), None)


def printer_busy():
    return STATUS.get("ok") and STATUS.get("state") in ("RUNNING", "PREPARE", "PAUSE", "SLICING")


_starting = threading.Lock()


def queue_start_next():
    """The plate is clear: start the next ready part. Returns (item, status)."""
    if not _starting.acquire(blocking=False):
        raise RuntimeError("Already starting the next print.")
    try:
        it = queue_next_ready()
        if not it:
            raise RuntimeError("Nothing in the queue is ready to print.")
        if printer_busy():
            raise RuntimeError(f"The printer is still busy: {STATUS.get('text')}.")
        log(f"Queue: starting {it['label']}")
        try:
            st = start_print(load(), it["name"])
        except Exception as e:
            with QLOCK:
                it["error"] = str(e); _qsave()
            log(f"Queue: didn't start ({e})")
            raise
        with QLOCK:
            if it in QUEUE:
                QUEUE.remove(it)
            _qsave()
        return it, st
    finally:
        _starting.release()


# ---------- Plate Builder: slice mixed plates on this PC ----------
SLICER_DIR = os.path.join(HERE, "slicer")
PROF_DIR = os.path.join(HERE, "prof")
JOBS_DIR = os.path.join(HERE, "plates")
PRUSA_VERSION = "2.7.2"                      # same slicer version the 3D Prints files are made with
PY_DEPS = ["numpy", "trimesh", "matplotlib", "networkx", "lxml"]
SETUP = {"running": False, "msg": "", "error": ""}
JOBS = {}


def console_python():
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        c = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(c):
            return c
    return exe


def find_slicer():
    if os.name != "nt":
        import shutil
        return shutil.which("prusa-slicer")
    for root, _, files in os.walk(SLICER_DIR):
        for f in files:
            if f.lower() == "prusa-slicer-console.exe":
                return os.path.join(root, f)
    return None


def builder_ready():
    missing = []
    if not find_slicer():
        missing.append("PrusaSlicer")
    if not all(os.path.exists(os.path.join(PROF_DIR, f)) for f in ("machine_start_gcode.gcode", "machine_end_gcode.gcode")):
        missing.append("A1 mini start/end G-code")
    code, _ = _run([console_python(), "-c", "import numpy, trimesh, matplotlib, networkx, lxml"], timeout=60)
    if code:
        missing.append("Python parts (numpy, trimesh, matplotlib)")
    return missing


def _download(url, dest, what):
    req = urllib.request.Request(url, headers={"User-Agent": "A1-mini-Print-Helper"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest + ".part", "wb") as f:
        total, got, last = int(r.headers.get("Content-Length") or 0), 0, 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk); got += len(chunk)
            if SETUP["running"] and total and time.time() - last > 1:
                SETUP["msg"] = f"Downloading {what}: {got * 100 // total}%"; last = time.time()
    os.replace(dest + ".part", dest)


def builder_setup():
    """One-time: PrusaSlicer (portable, no admin), Bambu's A1 mini start/end G-code, Python parts."""
    if SETUP["running"]:
        return
    SETUP.update(running=True, error="", msg="Starting setup…")
    try:
        os.makedirs(PROF_DIR, exist_ok=True)
        for f in ("machine_start_gcode.gcode", "machine_end_gcode.gcode", "NOTICE.txt"):
            SETUP["msg"] = "Downloading the A1 mini start/end G-code"
            _download(f"{SITE}print-helper/prof/{f}?t={int(time.time())}", os.path.join(PROF_DIR, f), f)
        SETUP["msg"] = "Installing Python parts (numpy, trimesh, matplotlib)… this takes a few minutes"
        code, out = _run([console_python(), "-m", "pip", "install", "--user", "--quiet", "--disable-pip-version-check"] + PY_DEPS, timeout=1800)
        if code:
            raise RuntimeError("pip couldn't install the Python parts: " + out[-400:])
        if not find_slicer():
            if os.name != "nt":
                raise RuntimeError("Install PrusaSlicer (prusa-slicer) first.")
            SETUP["msg"] = f"Finding PrusaSlicer {PRUSA_VERSION}"
            req = urllib.request.Request(f"https://api.github.com/repos/prusa3d/PrusaSlicer/releases/tags/version_{PRUSA_VERSION}",
                                         headers={"User-Agent": "A1-mini-Print-Helper", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                assets = json.load(r)["assets"]
            zips = [a for a in assets if "win64" in a["name"].lower() and a["name"].lower().endswith(".zip")]
            if not zips:
                raise RuntimeError("Couldn't find the Windows PrusaSlicer download on GitHub.")
            a = zips[0]
            os.makedirs(SLICER_DIR, exist_ok=True)
            zpath = os.path.join(SLICER_DIR, a["name"])
            _download(a["browser_download_url"], zpath, f"PrusaSlicer {PRUSA_VERSION} ({a['size'] // 1048576} MB)")
            SETUP["msg"] = "Unpacking PrusaSlicer"
            with zipfile.ZipFile(zpath) as z:
                z.extractall(SLICER_DIR)
            os.remove(zpath)
        missing = builder_ready()
        if missing:
            raise RuntimeError("Still missing: " + ", ".join(missing))
        SETUP["msg"] = "Ready"
        log("Plate Builder: slicing is set up")
    except Exception as e:
        SETUP["error"] = str(e); SETUP["msg"] = ""
        log(f"Plate Builder setup failed: {e}")
    finally:
        SETUP["running"] = False


def site_file(rel, max_age=3600):
    """A Plate Builder file from the 3D Prints site, cached on this PC for an hour (works offline after)."""
    cache = os.path.join(HERE, "cache", *rel.split("/"))
    fresh = os.path.exists(cache) and time.time() - os.path.getmtime(cache) < max_age
    if not fresh:
        try:
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            _download(f"{SITE}{urllib.parse.quote(rel)}?t={int(time.time()) // max_age}", cache, os.path.basename(rel))
        except Exception:
            if not os.path.exists(cache):
                raise
    with open(cache, "rb") as f:
        return f.read()


def builder_make(spec):
    """Start slicing an arranged plate. spec: {"fil", "infill", "name", "items": [{"stl", "x", "y", "rot"}]}"""
    fil = spec.get("fil", "PLA")
    if fil not in ("PLA", "PETG"):
        raise RuntimeError("Pick PLA or PETG.")
    items = spec.get("items") or []
    if not 0 < len(items) <= 200:
        raise RuntimeError("Put something on the plate first.")
    clean = []
    for it in items:
        stl = str(it.get("stl", ""))
        if not stl.startswith("builder/parts/") or ".." in stl or not stl.endswith(".stl"):
            raise RuntimeError("That part isn't from your 3D Prints page.")
        x, y, rot = float(it["x"]), float(it["y"]), int(it.get("rot", 0))
        if not (0 <= x <= 180 and 0 <= y <= 180) or rot % 90:
            raise RuntimeError("A part is off the plate.")
        clean.append({"stl": stl, "x": x, "y": y, "rot": rot})
    label = "Plate-" + time.strftime("%m%d-%H%M%S")
    jid = os.urandom(4).hex()
    JOBS[jid] = {"state": "slicing", "msg": "Getting the parts", "label": label, "fil": fil,
                 "name": spec.get("name") or "Mixed plate", "file": "", "minutes": 0, "grams": 0}
    threading.Thread(target=_builder_job, args=(jid, clean, fil, int(spec.get("infill", 20))), daemon=True).start()
    return jid


def _builder_job(jid, items, fil, infill):
    job = JOBS[jid]
    try:
        work = os.path.join(JOBS_DIR, job["label"])
        os.makedirs(work, exist_ok=True)
        local = {}
        for it in items:
            if it["stl"] not in local:
                site_file(it["stl"])
                local[it["stl"]] = os.path.join(HERE, "cache", *it["stl"].split("/"))
        spec = {"label": job["label"], "fil": fil, "infill": infill,
                "items": [{"file": local[i["stl"]], "x": i["x"], "y": i["y"], "rot": i["rot"]} for i in items]}
        jp = os.path.join(work, "job.json")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        job["msg"] = f"Slicing {len(items)} parts in {fil}… (a minute or two)"
        log(f"Plate Builder: slicing {job['name']} ({len(items)} parts, {fil})")
        env = dict(os.environ, PRUSA_SLICER=find_slicer() or "prusa-slicer")
        r = subprocess.run([console_python(), os.path.join(HERE, "plate_job.py"), jp], cwd=work, env=env,
                           capture_output=True, text=True, timeout=1800, creationflags=NO_WINDOW if os.name == "nt" else 0)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "The slicer failed.")
        out = os.path.join(work, "out", f"{job['label']}-{fil}-A1mini.gcode.3mf")
        info = zipfile.ZipFile(out).read("Metadata/slice_info.config").decode()
        import re as _re
        job.update(state="done", file=out, msg="Ready",
                   minutes=round(int(_re.search(r'prediction" value="(\d+)', info).group(1)) / 60),
                   grams=round(float(_re.search(r'weight" value="([\d.]+)', info).group(1))))
        log(f"Plate Builder: {job['name']} sliced: ~{job['minutes']} min, {job['grams']} g")
    except Exception as e:
        job.update(state="failed", msg=str(e))
        log(f"Plate Builder: slicing failed ({e})")


def builder_act(jid, act):
    job = JOBS.get(jid)
    if not job or job["state"] != "done":
        raise RuntimeError("That plate isn't ready.")
    name = os.path.basename(job["file"])
    s = load()
    if not job.get("on_sd"):
        log(f"Copying {name} to the printer")
        with open(job["file"], "rb") as f:
            upload(s, name, f.read())
        job["on_sd"] = True
        log(f"Copied {name} to the SD card")
    if act == "print":
        log(f"Starting {name}")
        return start_print(s, name)
    if act == "queue":
        queue_add(name, f"{job['name']} · {job['fil']}")
        return "queued"
    return "copied"


# ---------- pages ----------
# ---------- camera (A1 / A1 mini / P1: JPEG stream on port 6000) ----------
def camera_frame(s, timeout=10):
    """One JPEG from the printer's camera."""
    import struct
    raw = socket.create_connection((s["printer_ip"], 6000), timeout=timeout)
    try:
        so = printer_ctx().wrap_socket(raw, server_hostname=s["printer_ip"])
        auth = struct.pack("<IIII", 0x40, 0x3000, 0, 0) + b"bblp".ljust(32, b"\0") + s["access_code"].encode().ljust(32, b"\0")
        so.sendall(auth)
        def read(n):
            buf = b""
            while len(buf) < n:
                chunk = so.recv(n - len(buf))
                if not chunk:
                    raise RuntimeError("The camera closed the connection. Is LAN Only Mode on?")
                buf += chunk
            return buf
        for _ in range(5):
            size = struct.unpack("<I", read(16)[:4])[0]
            if not 0 < size < 5_000_000:
                raise RuntimeError("The camera sent something unexpected.")
            img = read(size)
            if img[:2] == b"\xff\xd8":
                return img
        raise RuntimeError("The camera didn't send a picture.")
    finally:
        try: raw.close()
        except Exception: pass


# ---------- printer monitor: keeps the latest status, records timelapses ----------
TL_DIR = os.path.join(HERE, "timelapses")
STATUS = {"text": "", "state": "", "raw": {}, "ok": False, "time": 0}


def safe_id(t):
    return "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in t)[:80].strip(".-") or "print"


def monitor():
    """Stays connected to the printer: keeps STATUS fresh and saves a camera frame at every layer change."""
    rec = None
    link, link_key, last_push = None, None, 0

    def grab():
        try:
            img = camera_frame(s)
            rec["n"] += 1
            with open(os.path.join(rec["dir"], f"{rec['n']:05d}.jpg"), "wb") as f:
                f.write(img)
            rec["last"] = time.time()
        except Exception as e:
            if rec["n"] == 0 and not rec.get("warned"):
                log(f"Timelapse: couldn't get a camera picture ({e})"); rec["warned"] = True

    while True:
        s = load()
        key = (s["printer_ip"], s["access_code"], s["serial"].upper())
        if not all(key):
            if link: link.close(); link = None
            STATUS.update(text="add the serial number in Settings to see it here", state="", ok=False, time=time.time())
            time.sleep(5); continue
        try:
            if link is None or key != link_key or not link.c.is_connected():
                if link: link.close()
                link, link_key = PrinterLink(s), key
                link.pushall(); last_push = time.time()
                link.wait_state(8)
                if not link.heard.is_set():
                    raise link.never_heard()
            link.changed.wait(3); link.changed.clear()
            if time.time() - last_push > 60:
                link.pushall(); last_push = time.time()
            st = dict(link.state)
            if "gcode_state" not in st:
                continue
            state = st["gcode_state"]
            STATUS.update(text=describe(st), state=state, raw=st, ok=True, time=time.time())
            if state == "RUNNING":
                task = st.get("subtask_name") or "print"
                if rec is None or rec["task"] != task:
                    d = os.path.join(TL_DIR, time.strftime("%Y-%m-%d_%H%M_") + safe_id(task))
                    os.makedirs(d, exist_ok=True)
                    with open(os.path.join(d, "info.json"), "w") as f:
                        json.dump({"task": task, "started": time.strftime("%Y-%m-%d %H:%M")}, f)
                    rec = {"dir": d, "task": task, "layer": None, "last": 0, "n": 0}
                    log(f"Recording timelapse for {task}")
                layer = st.get("layer_num")
                if (layer is not None and layer != rec["layer"]) or (layer is None and time.time() - rec["last"] > 30):
                    rec["layer"] = layer
                    grab()
            elif rec is not None and state in ("FINISH", "FAILED", "IDLE"):
                if state == "FINISH":
                    time.sleep(3); grab()          # the finished part
                log(f"Timelapse saved: {rec['task']} ({rec['n']} frames)")
                rec = None
                prune_timelapses()
        except Exception as e:
            if link: link.close()
            link = None
            STATUS.update(text="can't reach the printer right now", state="", ok=False, time=time.time())
            time.sleep(15)


def prune_timelapses(keep=30):
    try:
        ds = sorted(d for d in os.listdir(TL_DIR) if os.path.isdir(os.path.join(TL_DIR, d)))
        import shutil
        for d in ds[:-keep]:
            shutil.rmtree(os.path.join(TL_DIR, d), ignore_errors=True)
    except Exception:
        pass


def timelapses():
    out = []
    if not os.path.isdir(TL_DIR):
        return out
    for d in sorted(os.listdir(TL_DIR), reverse=True):
        full = os.path.join(TL_DIR, d)
        if not os.path.isdir(full):
            continue
        frames = sorted(f for f in os.listdir(full) if f.endswith(".jpg"))
        try:
            info = json.load(open(os.path.join(full, "info.json")))
        except Exception:
            info = {"task": d, "started": ""}
        out.append({"id": d, "frames": frames, **info})
    return out


def sd_timelapses(s):
    """Timelapse videos the printer itself saved on its SD card."""
    ftp = printer_ftp(s, 15)
    try:
        items = []
        for folder in ("/timelapse", "/timelapse/video"):
            try:
                for name, facts in ftp.mlsd(folder):
                    if name.lower().endswith((".avi", ".mp4")):
                        items.append((f"{folder}/{name}", int(facts.get("size", 0))))
            except Exception:
                try:
                    for name in ftp.nlst(folder):
                        if name.lower().endswith((".avi", ".mp4")):
                            items.append((name if name.startswith("/") else f"{folder}/{name}", 0))
                except Exception:
                    pass
        return sorted(set(items), reverse=True)
    finally:
        try: ftp.quit()
        except Exception: pass


def sd_download(s, path, out):
    """Stream a file from the printer's SD card into `out` (no TLS goodbye wait, see upload())."""
    ftp = printer_ftp(s, 30)
    try:
        ftp.voidcmd("TYPE I")
        conn = ftp.transfercmd(f"RETR {path}")
        try:
            while True:
                try:
                    chunk = conn.recv(65536)
                except (ssl.SSLZeroReturnError, ssl.SSLEOFError):
                    break
                if not chunk:
                    break
                out.write(chunk)
        finally:
            conn.close()
        try: ftp.voidresp()
        except Exception: pass
    finally:
        try: ftp.quit()
        except Exception: pass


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
.cam{display:block;width:100%;border-radius:10px;background:#000;margin:10px 0;min-height:120px;object-fit:contain}
input[type=range]{width:100%}.tlbar{display:flex;gap:6px;flex-wrap:wrap}
a.tl{display:flex;gap:12px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:10px;margin:0 0 10px;color:inherit;text-decoration:none}
a.tl img{width:110px;height:72px;object-fit:cover;border-radius:8px;background:#000}a.tl span{display:flex;flex-direction:column}a.tl small{color:var(--muted)}
.bar{height:10px;border-radius:99px;background:var(--line);overflow:hidden;margin:10px 0 4px}.bar i{display:block;height:100%;background:var(--accent)}
nav{flex-wrap:wrap}
@media (max-width:520px){.row.pr{flex-wrap:wrap}.row.pr>span:first-child{flex:1 1 100%}.row.pr>span:last-child{flex:1 1 100%;justify-content:flex-end}}
.qnext{border-color:var(--accent)}button.big{width:100%;font-size:17px;padding:14px;margin-top:6px}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:99px;background:var(--line);margin-left:4px}
.pill.ok{background:#2f8f5b22;color:var(--good)}.pill.err{background:#c0392b22}
.row.q>span:first-child{min-width:0;overflow-wrap:anywhere}.qa{display:flex;gap:4px;flex-shrink:0}.qa form{margin:0}
button.sm{padding:6px 10px;font-size:14px;min-width:36px}button.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
.foot{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}.foot a{color:inherit}
.kv>span:first-child{flex:none;color:var(--muted)}
.kv>span:last-child{display:block;flex:1 1 auto;min-width:0;text-align:right;overflow-wrap:anywhere}
.card small a{color:var(--accent);font-weight:600}
"""


def page(title, body):
    qn = f" ({len(QUEUE)})" if QUEUE else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class="w">
<h1>A1 mini <span>Print Helper</span></h1><p class="sub">Sends files from your 3D Prints page to the printer over Wi-Fi.</p>
<nav><a class="btn ghost" href="/">Prints</a><a class="btn ghost" href="/queue">Queue{qn}</a><a class="btn ghost" href="/builder">Plate Builder</a><a class="btn ghost" href="/status">Status</a><a class="btn ghost" href="/camera">Camera</a><a class="btn ghost" href="/timelapse">Timelapses</a><a class="btn ghost" href="/settings">Settings</a><a class="btn ghost" href="{SITE}" target="_blank">3D Prints page</a></nav>
{body}<p class="foot">Print Helper {VERSION} · <a href="/update">Check for updates</a></p></div></body></html>"""


NO_REPEAT = '<script>history.replaceState(null, "", "/")</script>'   # a reload must never re-send or re-print


def started_card(name, st):
    if st.get("confirmed"):
        return (f'<div class="card"><h3 class="ok">✓ Confirmed: printing {html.escape(name.replace(".gcode.3mf", ""))}</h3>'
                f'<p>The printer reports: <b>{html.escape(describe(st))}</b>.</p>'
                '<p><a class="btn" href="/status">Watch progress</a></p></div>')
    return (f'<div class="card"><h3>Sent the start command</h3><p>The printer accepted {html.escape(name)} but hasn\'t '
            'reported printing yet. Check the printer screen.</p><p><a class="btn" href="/status">Check status</a></p></div>')


def page_nav(html_text):
    return html_text  # page() already fills in the queue count


def home():
    s = load()
    warn = "" if s["printer_ip"] and s["access_code"] else '<div class="card"><span class="err">Set up the printer first:</span> open <a href="/settings">Settings</a>.</div>'
    try:
        with urllib.request.urlopen(SITE + "projects.json", timeout=20) as r:
            data = json.load(r)
    except Exception as e:
        return page("Prints", warn + f'<div class="card err">Couldn\'t load your 3D Prints list: {html.escape(str(e))}</div>')
    out = [warn, '<div class="card"><small><b>Print now</b> copies the file and starts printing. '
           '<b>Queue</b> lines it up to print after the current one. '
           '<b>Send</b> only puts it on the SD card. Make sure the plate is clear first.</small></div>']
    for p in data["projects"]:
        rows = []
        for pl in p.get("plates", []):
            for kind, path in (pl.get("sd") or {}).items():
                name = path.split("/")[-1]
                q = urllib.parse.urlencode({"url": SITE + path, "name": name})
                rows.append(f'<div class="row pr"><span>{html.escape(pl["label"])} <small>· {html.escape(kind)}</small></span>'
                            f'<span><a class="btn ghost" href="/send?{q}">Send</a> '
                            f'<a class="btn ghost" href="/queue/add?{q}&amp;{urllib.parse.urlencode({"label": pl["label"] + " · " + kind})}">Queue</a> '
                            f'<a class="btn" href="/send?{q}&amp;print=1">Print now</a></span></div>')
        if rows:
            out.append(f'<div class="card"><h3>{html.escape(p["name"])}</h3>{"".join(rows)}</div>')
    out.append('<div class="card"><small>Parts without a Send button need slicing in Bambu Studio first.</small></div>')
    return page("Prints", "".join(out))


def queue_page(msg=""):
    st = STATUS
    nxt = queue_next_ready()
    if not QUEUE:
        head = '<div class="card"><h3>Queue is empty</h3><small>Tap <b>Queue</b> on a part on the Prints page (or after a Send) to line it up.</small></div>'
    elif printer_busy():
        head = (f'<div class="card"><h3>Printing now</h3><p>{html.escape(st.get("text", ""))}</p>'
                + (f'<p>Next up: <b>{html.escape(nxt["label"])}</b>. When this print finishes, take it off the plate and tap '
                   '<b>Plate cleared, start next</b>.</p>' if nxt else "<p>Nothing is ready yet.</p>") + '</div>')
    elif nxt:
        done = st.get("state") == "FINISH"
        head = ('<div class="card qnext">'
                + (f'<p class="ok">{html.escape(st.get("text", ""))}. Take it off the plate first.</p>' if done else
                   '<p>The printer is free. Make sure the plate is clear.</p>')
                + f'<form method="post" action="/queue/next"><button class="big" type="submit">Plate cleared, start next: {html.escape(nxt["label"])}</button></form></div>')
    else:
        head = '<div class="card"><h3>Waiting for files</h3><small>Queued parts are still copying to the SD card.</small></div>'
    rows = []
    for i, it in enumerate(QUEUE):
        pill = {"ready": '<span class="pill ok">Ready</span>', "copying": '<span class="pill">Copying…</span>',
                "failed": '<span class="pill err">Problem</span>'}[it["state"]]
        err = f'<br><small class="err">{html.escape(it["error"])}</small>' if it.get("error") else ""
        f = lambda act, txt, cls="ghost": (f'<form method="post" action="/queue/{act}"><input type="hidden" name="id" value="{it["id"]}">'
                                           f'<button class="{cls} sm" type="submit" aria-label="{txt}">{txt}</button></form>')
        acts = (f("up", "↑") if i else "") + (f("down", "↓") if i < len(QUEUE) - 1 else "") \
            + (f("retry", "Retry") if it["state"] == "failed" else "") + f("remove", "✕")
        rows.append(f'<div class="row q"><span><b>{i + 1}.</b> {html.escape(it["label"])} {pill}{err}</span><span class="qa">{acts}</span></div>')
    lst = f'<div class="card"><h3>In the queue ({len(QUEUE)})</h3>{"".join(rows)}</div>' if rows else ""
    auto = '<script>setTimeout(()=>location.replace("/queue"),8000)</script>' if any(it["state"] == "copying" for it in QUEUE) or printer_busy() else ""
    return page("Queue", msg + head + lst + auto)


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

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def _note_visitor(self):
        ip = self.client_address[0]
        if not ip.startswith("127.") and ip not in ("::1", lan_ip()):
            LAST_REMOTE.update(ip=ip, time=time.time())

    def do_GET(self):
        self._note_visitor()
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
        if u.path == "/camera.jpg":
            try:
                img = camera_frame(load())
            except Exception as e:
                return self._send(str(e), 502)
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg"); self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(img))); self.end_headers()
            return self.wfile.write(img)
        if u.path == "/camera":
            body = ('<div class="card"><h3>Live camera</h3><img id="cam" class="cam" alt="Printer camera">'
                    '<p id="camerr" class="err" hidden></p><small id="camst">Connecting…</small></div>'
                    '<script>const im=document.getElementById("cam"),er=document.getElementById("camerr"),st=document.getElementById("camst");'
                    'function next(){const u=new Image();u.onload=()=>{im.src=u.src;er.hidden=true;st.textContent="Live · "+new Date().toLocaleTimeString();setTimeout(next,1000)};'
                    'u.onerror=()=>{er.hidden=false;er.textContent="Couldn\'t get a picture. The camera works when the printer is in LAN Only Mode.";setTimeout(next,4000)};'
                    'u.src="/camera.jpg?t="+Date.now()}next()</script>')
            return self._send(page("Camera", body))
        if u.path == "/timelapse":
            cards = []
            for t in timelapses():
                if not t["frames"]:
                    continue
                first = urllib.parse.quote(t["id"]) + "/" + t["frames"][-1]
                cards.append(f'<a class="tl" href="/timelapse/{urllib.parse.quote(t["id"])}"><img src="/tl/{first}" alt="">'
                             f'<span><b>{html.escape(t["task"])}</b><small>{html.escape(t["started"])} · {len(t["frames"])} frames</small></span></a>')
            body = ('<div class="card"><h3>Timelapses</h3><small>Recorded by the helper: one camera picture per layer while printing.</small></div>'
                    + ("".join(cards) or '<div class="card"><small>None yet. The next print gets recorded automatically while this helper is running.</small></div>')
                    + '<div class="card"><h3>On the printer\'s SD card</h3><p><a class="btn ghost" href="/timelapse/sd">Show the printer\'s own timelapse videos</a></p>'
                      '<small>Those are .avi files: download them to the PC and play them in VLC or the Windows Media Player.</small></div>')
            return self._send(page("Timelapses", body))
        if u.path == "/timelapse/sd":
            try:
                vids = sd_timelapses(load())
                rows = "".join(f'<div class="row"><span>{html.escape(pth.split("/")[-1])} <small>{(sz // 1048576) or "<1"} MB</small></span>'
                               f'<span><a class="btn ghost" href="/sdfile?{urllib.parse.urlencode({"path": pth})}" download>Download</a></span></div>'
                               for pth, sz in vids)
                body = f'<div class="card"><h3>Printer timelapse videos</h3>{rows or "<small>No timelapse videos on the SD card.</small>"}</div>'
            except Exception as e:
                body = f'<div class="card"><h3 class="err">Couldn\'t read the SD card</h3><p>{html.escape(str(e))}</p></div>'
            return self._send(page("Printer timelapses", body))
        if u.path.startswith("/timelapse/"):
            tid = urllib.parse.unquote(u.path[len("/timelapse/"):])
            t = next((x for x in timelapses() if x["id"] == tid), None)
            if not t or not t["frames"]:
                return self._send(page("Timelapse", '<div class="card">Not found.</div>'), 404)
            frames = json.dumps([f"/tl/{urllib.parse.quote(tid)}/{f}" for f in t["frames"]])
            body = (f'<div class="card"><h3>{html.escape(t["task"])}</h3><small>{html.escape(t["started"])} · {len(t["frames"])} frames</small>'
                    '<img id="tlimg" class="cam" alt="Timelapse"><input id="tlpos" type="range" min="0" value="0">'
                    '<p class="tlbar"><button id="tlplay">Pause</button> <a class="btn ghost" href="#" data-fps="6">Slow</a> '
                    '<a class="btn ghost" href="#" data-fps="15">Normal</a> <a class="btn ghost" href="#" data-fps="30">Fast</a></p></div>'
                    f'<script>const F={frames},im=document.getElementById("tlimg"),pos=document.getElementById("tlpos"),pb=document.getElementById("tlplay");'
                    'pos.max=F.length-1;let i=0,fps=15,run=true,tm;F.forEach(u=>{const x=new Image();x.src=u});'
                    'function show(){im.src=F[i];pos.value=i}function step(){if(run){i=(i+1)%F.length;show()}tm=setTimeout(step,i===F.length-1?1200:1000/fps)}'
                    'pb.onclick=()=>{run=!run;pb.textContent=run?"Pause":"Play"};pos.oninput=()=>{i=+pos.value;run=false;pb.textContent="Play";show()};'
                    'document.querySelectorAll("[data-fps]").forEach(a=>a.onclick=e=>{e.preventDefault();fps=+a.dataset.fps});show();step()</script>')
            return self._send(page("Timelapse", body))
        if u.path.startswith("/tl/"):
            parts = [urllib.parse.unquote(x) for x in u.path[4:].split("/")]
            if len(parts) != 2 or any(x in ("", ".", "..") or "\\" in x for x in parts) or not parts[1].endswith(".jpg"):
                return self._send("", 404)
            fp = os.path.join(TL_DIR, parts[0], parts[1])
            if not os.path.isfile(fp):
                return self._send("", 404)
            data = open(fp, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg"); self.send_header("Cache-Control", "max-age=86400")
            self.send_header("Content-Length", str(len(data))); self.end_headers()
            return self.wfile.write(data)
        if u.path == "/sdfile":
            pth = q.get("path", "")
            if not pth.startswith("/timelapse/") or ".." in pth or not pth.lower().endswith((".avi", ".mp4")):
                return self._send("", 404)
            buf = io.BytesIO()
            try:
                sd_download(load(), pth, buf)
            except Exception as e:
                return self._send(page("Download", f'<div class="card err">{html.escape(str(e))}</div>'), 502)
            data = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4" if pth.lower().endswith(".mp4") else "video/x-msvideo")
            self.send_header("Content-Disposition", f'attachment; filename="{pth.split("/")[-1]}"')
            self.send_header("Content-Length", str(len(data))); self.end_headers()
            return self.wfile.write(data)
        if u.path == "/status":
            try:
                st = printer_status(load())
                state = st.get("gcode_state", "")
                cls = "ok" if state in ("RUNNING", "PREPARE", "FINISH") else ("err" if state == "FAILED" else "")
                rows = [("Status", describe(st))]
                for label, key, unit in (("Nozzle", "nozzle_temper", " °C"), ("Bed", "bed_temper", " °C")):
                    if st.get(key) not in (None, ""):
                        rows.append((label, f"{round(float(st[key]))}{unit}"))
                if st.get("print_error"):
                    rows.append(("Error code", str(st["print_error"])))
                table = "".join(f'<div class="row kv"><span>{html.escape(k)}</span><span>{html.escape(v)}</span></div>' for k, v in rows)
                pct = st.get("mc_percent") if state in ("RUNNING", "PAUSE") else None
                bar = (f'<div class="bar"><i style="width:{int(pct)}%"></i></div>' if pct not in (None, "") else "")
                body = (f'<div class="card"><h3 class="{cls}">{html.escape(STATE_TEXT.get(state, state.title()))}</h3>{bar}{table}'
                        + ('<img class="cam" src="/camera.jpg?t=' + str(int(time.time())) + '" alt="Camera" onerror="this.remove()">' if state in ("RUNNING", "PREPARE", "PAUSE") else "")
                        + '<small>Updates every 10 seconds. <a href="/camera">Live camera</a> · <a href="/timelapse">Timelapses</a></small></div>'
                        '<script>setTimeout(()=>location.reload(),10000)</script>')
            except Exception as e:
                body = f'<div class="card"><h3 class="err">Couldn\'t read the printer</h3><p>{html.escape(str(e))}</p></div>'
            return self._send(page("Printer status", body))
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
                if isinstance(result, dict):
                    body = started_card(name, result)
                else:
                    pq = urllib.parse.urlencode({"name": name})
                    body = (f'<div class="card"><h3 class="ok">Sent {html.escape(name)}</h3><p>It\'s on the printer\'s SD card.</p>'
                            f'<p><a class="btn" href="/print?{pq}">Print now</a> '
                            f'<form method="post" action="/queue/add" style="display:inline"><input type="hidden" name="name" value="{html.escape(name)}">'
                            '<button class="ghost" type="submit">Add to queue</button></form></p>'
                            '<small>Or start it on the printer screen (SD card files).</small></div>')
            except Exception as e:
                log(f"Failed: {e}")
                body = f'<div class="card"><h3 class="err">Didn\'t send</h3><p>{html.escape(str(e))}</p></div>'
            body += '<div class="card"><div class="log">' + html.escape("\n".join(LOG[:8])) + "</div></div>"
            return self._send(page("Send", body + NO_REPEAT))
        if u.path == "/builder":
            try:
                with open(os.path.join(HERE, "builder.html"), encoding="utf-8") as f:
                    return self._send(f.read().replace("@@SITE@@", "/builder/site/").replace("@@VERSION@@", VERSION))
            except OSError:
                return self._send(page("Plate Builder", '<div class="card err">The Plate Builder files are missing. Update the helper.</div>'), 500)
        if u.path.startswith("/builder/site/"):
            rel = urllib.parse.unquote(u.path[len("/builder/site/"):])
            if not rel.startswith("builder/") or ".." in rel or "\\" in rel:
                return self._send("", 404)
            try:
                data = site_file(rel)
            except Exception as e:
                return self._send(str(e), 502)
            self.send_response(200)
            self.send_header("Content-Type", "application/json" if rel.endswith(".json") else "application/octet-stream")
            self.send_header("Cache-Control", "no-store" if rel.endswith(".json") else "max-age=3600")
            self.send_header("Content-Length", str(len(data))); self.end_headers()
            return self.wfile.write(data)
        if u.path == "/builder/ready":
            return self._json({"missing": builder_ready() if not SETUP["running"] else ["setup running"], "setup": SETUP,
                               "printer": {"ok": STATUS.get("ok"), "state": STATUS.get("state"), "text": STATUS.get("text")}})
        if u.path == "/builder/job":
            job = JOBS.get(q.get("id", ""))
            return self._json({k: v for k, v in job.items() if k != "file"} if job else {"state": "missing"})
        if u.path == "/queue":
            return self._send(page_nav(queue_page()))
        if u.path == "/queue/add":
            try:
                it = queue_add(q.get("name", ""), q.get("label", ""), q.get("url") or None)
                msg = f'<div class="card ok">Added <b>{html.escape(it["label"])}</b> to the queue.</div>'
            except Exception as e:
                msg = f'<div class="card err">{html.escape(str(e))}</div>'
            return self._send(page_nav(queue_page(msg)).replace("</body>", '<script>history.replaceState(null,"","/queue")</script></body>'))
        if u.path == "/print":
            name = q.get("name", "")
            if not name.endswith(".gcode.3mf") or "/" in name or "\\" in name:
                return self._send(page("Print", '<div class="card err">That isn\'t a ready-to-print file.</div>'), 400)
            try:
                log(f"Starting {name}")
                body = started_card(name, start_print(load(), name))
            except Exception as e:
                log(f"Failed: {e}")
                body = f'<div class="card"><h3 class="err">Didn\'t start</h3><p>{html.escape(str(e))}</p></div>'
            body += '<div class="card"><div class="log">' + html.escape("\n".join(LOG[:8])) + "</div></div>"
            return self._send(page("Print", body + NO_REPEAT))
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
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n).decode()
        if self.path.startswith("/builder/"):
            try:
                data = json.loads(raw or "{}")
                if self.path == "/builder/setup":
                    threading.Thread(target=builder_setup, daemon=True).start()
                    return self._json({"ok": True})
                if self.path == "/builder/make":
                    return self._json({"id": builder_make(data)})
                if self.path == "/builder/act":
                    res = builder_act(data.get("id", ""), data.get("act", ""))
                    if isinstance(res, dict):
                        msg = ("✓ Confirmed: the printer is printing it. " + describe(res)) if res.get("confirmed") else \
                              "Sent the start command, but the printer hasn't reported printing yet. Check the printer screen."
                    else:
                        msg = {"queued": "Added to the queue. It's on the SD card, ready to go.",
                               "copied": "It's on the printer's SD card."}[res]
                    return self._json({"ok": True, "msg": msg})
                return self._json({"error": "Not found"}, 404)
            except Exception as e:
                log(f"Plate Builder: {e}")
                return self._json({"error": str(e)}, 400)
        f = dict(urllib.parse.parse_qsl(raw))
        if self.path.startswith("/queue/"):
            act, msg = self.path[len("/queue/"):], ""
            try:
                if act == "add":
                    it = queue_add(f.get("name", ""), f.get("label", ""), f.get("url") or None)
                    msg = f'<div class="card ok">Added <b>{html.escape(it["label"])}</b> to the queue.</div>'
                elif act == "remove": queue_remove(f.get("id", ""))
                elif act == "up": queue_move(f.get("id", ""), -1)
                elif act == "down": queue_move(f.get("id", ""), 1)
                elif act == "retry": queue_retry(f.get("id", ""))
                elif act == "next":
                    it, st = queue_start_next()
                    msg = started_card(it["name"], st)
                else:
                    return self._send("", 404)
            except Exception as e:
                msg = f'<div class="card err">{html.escape(str(e))}</div>'
            # Post/Redirect/Get would lose the message; replace the URL so a reload can't repeat the action
            return self._send(page_nav(queue_page(msg)).replace("</body>", '<script>history.replaceState(null,"","/queue")</script></body>'))
        if self.path != "/settings":
            return self._send("", 404)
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


# ---------- Windows Firewall: let the iPhone reach the helper ----------
FW_RULE = "A1 mini Print Helper"
LAST_REMOTE = {}          # {"ip", "time"}: last visit from another device (proves the firewall lets it in)
NO_WINDOW = 0x08000000


def _run(args, timeout=15):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           creationflags=NO_WINDOW if os.name == "nt" else 0)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, str(e)


def iphone_access():
    """(ok, text) - whether other devices can reach port 8800 through Windows Firewall."""
    if LAST_REMOTE:
        return True, f"iPhone access: working (last visit from {LAST_REMOTE['ip']} at {time.strftime('%H:%M', time.localtime(LAST_REMOTE['time']))})"
    if os.name != "nt":
        return True, "iPhone access: OK"
    code, out = _run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={FW_RULE}"])
    has_rule = code == 0 and str(PORT) in out
    _, prof = _run(["powershell", "-NoProfile", "-Command",
                    "(Get-NetConnectionProfile | Select-Object -ExpandProperty NetworkCategory) -join ','"])
    prof = prof.strip() or "unknown"
    if has_rule:
        return True, f"iPhone access: allowed through Windows Firewall (network: {prof})"
    return False, (f"iPhone access may be blocked by Windows Firewall (network: {prof}). "
                   "Click Fix iPhone access, then Yes on the Windows prompt.")


def fix_iphone_access():
    """Add an inbound rule for port 8800 (asks Windows for admin rights once)."""
    import ctypes
    args = (f'advfirewall firewall add rule name="{FW_RULE}" dir=in action=allow protocol=TCP '
            f'localport={PORT} profile=any')
    _run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={FW_RULE}"])   # no duplicates (works only as admin)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "netsh.exe", args, None, 0)
    if rc <= 32:
        raise RuntimeError("Windows didn't allow the change (the prompt was declined or closed).")
    log("Asked Windows to allow iPhone access (port 8800)")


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
    root.geometry("540x760")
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
    ttk.Button(b1, text="Timelapses", style="G.TButton", command=lambda: webbrowser.open(f"http://localhost:{PORT}/timelapse")).pack(side="left", padx=6)

    # printer summary
    c2 = card(root)
    printer = tk.Label(c2, text="", font=(F, 10), fg=INK, bg=PANEL, justify="left", anchor="w")
    printer.pack(fill="x", padx=12, pady=(10, 0))
    pstat = tk.Label(c2, text="Printer status: checking…", font=(F, 10, "bold"), fg=MUTED, bg=PANEL, justify="left", anchor="w", wraplength=460)
    pstat.pack(fill="x", padx=12, pady=(2, 10))
    def show_status():
        st = STATUS
        if st["ok"]:
            col = GOOD if st["state"] in ("RUNNING", "PREPARE", "FINISH") else BAD if st["state"] == "FAILED" else INK
            pstat.configure(text="Printer: " + st["text"], fg=col)
        elif st["text"]:
            pstat.configure(text="Printer status: " + st["text"], fg=MUTED)
        root.after(2000, show_status)
    show_status()
    def refresh_printer():
        s = load()
        if s["printer_ip"] and s["access_code"]:
            t = f"Printer: {s['printer_ip']}"
            t += f"   ·   Serial: {s['serial'] or 'not set (needed for Print now)'}"
        else:
            t = "Printer not set up yet. Click Settings."
        printer.configure(text=t, fg=INK if s["printer_ip"] else BAD)

    # print queue
    cq = card(root)
    q_top = tk.Frame(cq, bg=PANEL); q_top.pack(fill="x", padx=12, pady=(10, 4))
    q_msg = tk.Label(q_top, text="", font=(F, 10), fg=INK, bg=PANEL, anchor="w", justify="left", wraplength=360)
    q_msg.pack(side="left", fill="x", expand=True)
    q_view = ttk.Button(q_top, text="Queue", style="G.TButton",
                        command=lambda: webbrowser.open(f"http://localhost:{PORT}/queue"))
    q_view.pack(side="right")
    q_row = tk.Frame(cq, bg=PANEL); q_row.pack(fill="x", padx=12, pady=(0, 8))
    q_btn = ttk.Button(q_row, text="Plate cleared, start next", style="A.TButton")
    qstate = {"note": "", "until": 0, "busy": False}
    def start_next():
        qstate["busy"] = True; q_btn.state(["disabled"])
        qstate["note"], qstate["until"] = "Starting the next print…", time.time() + 120
        def work():
            try:
                it, st = queue_start_next()
                note = (f"✓ Confirmed: printing {it['label']}" if st.get("confirmed")
                        else f"Sent the start command for {it['label']}. Check the printer screen.")
            except Exception as e:
                note = f"Didn't start: {e}"
            def done():
                qstate.update(note=note, until=time.time() + 30, busy=False); q_btn.state(["!disabled"])
            root.after(0, done)
        threading.Thread(target=work, daemon=True).start()
    q_btn.configure(command=start_next)
    def show_queue():
        nxt = queue_next_ready()
        n = len(QUEUE)
        if qstate["note"] and time.time() < qstate["until"]:
            txt, col = qstate["note"], INK
        elif not n:
            txt, col = "Queue: empty. Tap Queue on a part to line it up.", MUTED
        elif printer_busy():
            txt, col = f"Queue: {n} waiting." + (f" Next: {nxt['label']}" if nxt else ""), INK
        elif nxt:
            done = STATUS.get("state") == "FINISH"
            txt = (f"Print finished. Take it off the plate, then start: {nxt['label']}" if done
                   else f"Queue: {n} waiting. Plate clear? Next: {nxt['label']}")
            col = ACCENT
        else:
            txt, col = f"Queue: {n} waiting (copying to the SD card…)", MUTED
        q_msg.configure(text=txt, fg=col)
        show_btn = bool(nxt) and not printer_busy() and STATUS.get("ok") and not qstate["busy"]
        if show_btn and not q_btn.winfo_ismapped():
            q_btn.pack(fill="x")
        elif not show_btn and q_btn.winfo_ismapped() and not qstate["busy"]:
            q_btn.pack_forget()
        root.after(1000, show_queue)
    show_queue()

    # iPhone access (Windows Firewall)
    cfw = card(root)
    fw_row = tk.Frame(cfw, bg=PANEL); fw_row.pack(fill="x", padx=12, pady=10)
    fw_msg = tk.Label(fw_row, text="Checking iPhone access…", font=(F, 10), fg=MUTED, bg=PANEL, anchor="w", justify="left", wraplength=300)
    fw_msg.pack(side="left", fill="x", expand=True)
    fw_btn = ttk.Button(fw_row, text="Fix iPhone access", style="A.TButton")
    def check_fw():
        def work():
            ok, txt = iphone_access()
            def done():
                fw_msg.configure(text=txt, fg=GOOD if ok else ACCENT)
                if ok: fw_btn.pack_forget()
                else:
                    fw_btn.pack(side="right")
                    root.after(30000, check_fw)
            root.after(0, done)
        threading.Thread(target=work, daemon=True).start()
    def do_fix():
        fw_msg.configure(text="Waiting for you to click Yes on the Windows prompt…", fg=MUTED)
        def work():
            try:
                fix_iphone_access()
                time.sleep(3)
            except Exception as e:
                root.after(0, lambda: fw_msg.configure(text=str(e), fg=BAD)); return
            root.after(0, check_fw)
        threading.Thread(target=work, daemon=True).start()
    fw_btn.configure(command=do_fix)
    if os.name == "nt":
        check_fw()
    else:
        cfw.pack_forget()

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
    threading.Thread(target=monitor, daemon=True).start()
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
