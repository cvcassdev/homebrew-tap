#!/usr/bin/env python3
"""Hamlib rigctld Control - GTK4 front end for configuring and running rigctld.

Requires: python3-gobject, gtk4, hamlib (rigctld + rigctl in PATH).
Fedora:   sudo dnf install python3-gobject gtk4 hamlib
"""
import glob
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import time

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

APP_ID = "org.k6eq.RigctldGui"
CONFIG_PATH = os.path.join(GLib.get_user_config_dir(), "rigctld-gui", "config.json")
STATE_DIR = os.path.join(GLib.get_user_state_dir(), "rigctld-gui")
PID_FILE = os.path.join(STATE_DIR, "rigctld.pid")
LOG_FILE = os.path.join(STATE_DIR, "rigctld.log")
SERVICE_NAME = "rigctld.service"
UNIT_DIR = os.path.join(GLib.get_user_config_dir(), "systemd", "user")
UNIT_PATH = os.path.join(UNIT_DIR, SERVICE_NAME)
MAX_LOG_LINES = 2000


# --------------------------------------------------------------------------- #
# Widgets
# --------------------------------------------------------------------------- #
def ellipsized_factory():
    """Dropdown item factory whose labels truncate instead of widening the window."""
    factory = Gtk.SignalListItemFactory()

    def setup(_f, item):
        item.set_child(Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END,
                                 max_width_chars=30))

    def bind(_f, item):
        item.get_child().set_text(item.get_item().get_string())

    factory.connect("setup", setup)
    factory.connect("bind", bind)
    return factory


class Choice(Gtk.DropDown):
    """Dropdown holding (label, value) pairs; searchable."""

    def __init__(self, items, default=0):
        labels = [label for label, _ in items]
        values = [value for _, value in items]
        super().__init__(model=Gtk.StringList.new(labels))
        self.values = values
        self.set_factory(ellipsized_factory())
        self.set_enable_search(True)
        self.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.set_selected(default)

    def value(self):
        idx = self.get_selected()
        return self.values[idx] if idx < len(self.values) else None

    def set_value(self, value):
        if value in self.values:
            self.set_selected(self.values.index(value))

    def set_items(self, items, select=None):
        model = self.get_model()
        model.splice(0, model.get_n_items(), [label for label, _ in items])
        self.values = [value for _, value in items]
        if select in self.values:
            self.set_selected(self.values.index(select))
        elif self.values:
            self.set_selected(0)


DEFAULT = ("Default", None)


def int_choices(values):
    return [DEFAULT] + [(str(v), v) for v in values]


BAUD_RATES = [300, 1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200, 230400, 460800]

PARITY = [DEFAULT, ("None", "None"), ("Even", "Even"), ("Odd", "Odd"),
          ("Mark", "Mark"), ("Space", "Space")]
HANDSHAKE = [DEFAULT, ("None", "None"), ("XON/XOFF", "XONXOFF"), ("Hardware (RTS/CTS)", "Hardware")]
LINE_STATE = [DEFAULT, ("Unset", "Unset"), ("ON", "ON"), ("OFF", "OFF")]
PTT_TYPES = [("Default (rig decides)", None), ("RIG (CAT command)", "RIG"),
             ("RIGMICDATA", "RIGMICDATA"), ("DTR", "DTR"), ("RTS", "RTS"),
             ("Parallel", "PARALLEL"), ("CM108 GPIO", "CM108"), ("GPIO", "GPIO"),
             ("GPION (inverted)", "GPION"), ("None", "NONE")]
DCD_TYPES = [("Default (rig decides)", None), ("RIG (CAT command)", "RIG"),
             ("DSR", "DSR"), ("CTS", "CTS"), ("CD", "CD"), ("Parallel", "PARALLEL"),
             ("CM108 GPIO", "CM108"), ("GPIO", "GPIO"), ("GPION (inverted)", "GPION"),
             ("None", "NONE")]
LISTEN_ADDRS = [("Localhost only (127.0.0.1)", "127.0.0.1"),
                ("All IPv4 interfaces (0.0.0.0)", "0.0.0.0"),
                ("IPv6 localhost (::1)", "::1"),
                ("All interfaces (::)", "::")]
VERBOSITY = [("0 - Bug only", 0), ("1 - Error", 1), ("2 - Warning", 2),
             ("3 - Verbose", 3), ("4 - Trace", 4), ("5 - Cache", 5)]


EXTRA_BIN_DIRS = [
    "/home/linuxbrew/.linuxbrew/bin",
    os.path.expanduser("~/.linuxbrew/bin"),
    "/opt/homebrew/bin",
    "/usr/local/bin",
]


def find_tool(name, override_dir=""):
    """Locate a hamlib binary: override dir, then PATH, then Homebrew locations."""
    dirs = ([override_dir] if override_dir else []) + EXTRA_BIN_DIRS
    for d in dirs:
        cand = os.path.join(os.path.expanduser(d), name)
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return shutil.which(name)


def load_rig_models(rigctl):
    """Parse `rigctl -l` into ([(label, model_number)], error_or_None)."""
    if not rigctl:
        return [], "rigctl not found in PATH or Homebrew locations"
    try:
        res = subprocess.run([rigctl, "-l"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return [], f"Could not run {rigctl}: {e}"
    rigs = []
    for line in res.stdout.splitlines():
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 3 and parts[0].isdigit():
            rigs.append((int(parts[0]), parts[1], parts[2]))
    if not rigs:
        head = "\n".join((res.stdout + res.stderr).splitlines()[:5])
        return [], f"No rigs parsed from `{rigctl} -l` (exit {res.returncode}). Output:\n{head}"
    rigs.sort(key=lambda r: (r[1].lower(), r[2].lower()))
    return [(f"{mfg} {model}  [{num}]", num) for num, mfg, model in rigs], None


def detect_ports():
    ports = sorted(glob.glob("/dev/serial/by-id/*"))
    for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/ttyAMA*", "/dev/rfcomm*"):
        ports += sorted(glob.glob(pattern))
    return ports


# --------------------------------------------------------------------------- #
# Main window
# --------------------------------------------------------------------------- #
class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Hamlib rigctld Control")
        self.set_default_size(760, 840)
        self.set_size_request(640, 620)
        self.svc_installed = False
        self.svc_active = False
        self._svc_ticks = 0
        self.popen = None
        self.running = False
        self.log_offset = 0
        self.fields = {}
        self._loading = True

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for side in ("start", "end", "top", "bottom"):
            getattr(root, f"set_margin_{side}")(10)
        self.set_child(root)

        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, vexpand=True)
        paned.set_position(460)
        root.append(paned)

        # ---- settings (scrollable) ----
        self.settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=200)
        scroll.set_child(self.settings_box)
        paned.set_start_child(scroll)
        paned.set_resize_start_child(True)
        paned.set_shrink_start_child(True)
        paned.set_shrink_end_child(False)
        paned.set_resize_end_child(False)
        self.build_settings()

        # ---- bottom: preview, buttons, log ----
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bottom.set_margin_top(8)
        paned.set_end_child(bottom)

        self.preview = Gtk.Label(xalign=0, yalign=0, selectable=True, wrap=True,
                                 wrap_mode=Pango.WrapMode.WORD_CHAR)
        self.preview.add_css_class("monospace")
        bottom.append(Gtk.Label(label="<b>Command</b>", use_markup=True, xalign=0))
        preview_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                            min_content_height=56, max_content_height=56)
        preview_scroll.set_child(self.preview)
        bottom.append(preview_scroll)

        buttons = Gtk.Box(spacing=6)
        self.start_btn = Gtk.Button(label="Start rigctld")
        self.start_btn.add_css_class("suggested-action")
        self.start_btn.connect("clicked", self.on_toggle)
        self.test_btn = Gtk.Button(label="Test (read frequency)")
        self.test_btn.connect("clicked", self.on_test)
        copy_btn = Gtk.Button(label="Copy command")
        copy_btn.connect("clicked", self.on_copy)
        clear_btn = Gtk.Button(label="Clear log")
        clear_btn.connect("clicked", lambda *_: self.log_buf.set_text(""))
        self.status = Gtk.Label(label="Stopped", xalign=1, hexpand=True)
        for b in (self.start_btn, self.test_btn, copy_btn, clear_btn, self.status):
            buttons.append(b)
        bottom.append(buttons)

        svc = Gtk.Box(spacing=6)
        self.svc_label = Gtk.Label(label="Service: …", xalign=0, hexpand=True)
        self.svc_install_btn = Gtk.Button(label="Install service")
        self.svc_install_btn.set_tooltip_text(
            "Write a systemd user unit from the current settings, enable it and (re)start it")
        self.svc_install_btn.connect("clicked", lambda *_: self.install_service())
        self.svc_remove_btn = Gtk.Button(label="Remove service")
        self.svc_remove_btn.set_tooltip_text("Stop, disable and delete the systemd user unit")
        self.svc_remove_btn.connect("clicked", lambda *_: self.remove_service())
        for b in (self.svc_label, self.svc_install_btn, self.svc_remove_btn):
            svc.append(b)
        bottom.append(svc)

        self.log_buf = Gtk.TextBuffer()
        self.log_view = Gtk.TextView(buffer=self.log_buf, editable=False, monospace=True,
                                     wrap_mode=Gtk.WrapMode.WORD_CHAR)
        log_scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                        min_content_height=130)
        log_scroll.set_child(self.log_view)
        bottom.append(log_scroll)

        self.load_config()
        self._loading = False
        self.reload_models()
        self.connect("close-request", self.on_close)

        # Re-attach to a rigctld left running by a previous GUI session
        try:
            self.log_offset = max(0, os.path.getsize(LOG_FILE) - 3000)
        except OSError:
            self.log_offset = 0
        pid = self.running_pid()
        if pid:
            self.log(f"Attached to running rigctld (pid {pid})")
            self.set_running(True, pid)
        self.refresh_service()
        GLib.timeout_add(500, self.tick)

    # ------------------------------------------------------------------ UI
    def section(self, title):
        grid = Gtk.Grid(column_spacing=10, row_spacing=6)
        for side in ("start", "end", "top", "bottom"):
            getattr(grid, f"set_margin_{side}")(8)
        frame = Gtk.Frame(label=title)
        frame.set_child(grid)
        self.settings_box.append(frame)
        return grid

    def row(self, grid, r, label, widget, name=None, hint=None):
        lbl = Gtk.Label(label=label, xalign=0)
        widget.set_hexpand(True)
        grid.attach(lbl, 0, r, 1, 1)
        grid.attach(widget, 1, r, 1, 1)
        if hint:
            widget.set_tooltip_text(hint)
        if name:
            self.register(name, widget)
        return widget

    def register(self, name, w):
        self.fields[name] = w
        if isinstance(w, Choice):
            w.connect("notify::selected", self.changed)
        elif isinstance(w, Gtk.Entry):
            w.connect("notify::text", self.changed)
        elif isinstance(w, Gtk.SpinButton):
            w.connect("value-changed", self.changed)
        elif isinstance(w, Gtk.CheckButton):
            w.connect("toggled", self.changed)

    def build_settings(self):
        # --- Rig ---
        g = self.section("Radio")
        self.pending_model = None
        self.row(g, 0, "Rig model", Choice([("Loading rig list…", None)]), "model",
                 "Type to search. Equivalent to rigctld -m")
        bin_box = Gtk.Box(spacing=6)
        self.bin_entry = Gtk.Entry(hexpand=True, placeholder_text="Auto (PATH, then Homebrew locations)")
        self.bin_entry.connect("activate", lambda *_: self.reload_models())
        reload_btn = Gtk.Button(label="Reload rig list")
        reload_btn.connect("clicked", lambda *_: self.reload_models())
        bin_box.append(self.bin_entry)
        bin_box.append(reload_btn)
        self.row(g, 1, "Hamlib bin dir", bin_box,
                 hint="Directory containing rigctl/rigctld, e.g. /home/linuxbrew/.linuxbrew/bin")
        self.register("bin_dir", self.bin_entry)

        # --- Serial ---
        g = self.section("Serial / device")
        port_box = Gtk.Box(spacing=6)
        self.port_entry = Gtk.Entry(hexpand=True, placeholder_text="/dev/ttyUSB0 (or host:port for network rigs)")
        self.port_list = Gtk.DropDown(model=Gtk.StringList.new([]))
        self.port_list.connect("notify::selected", self.on_port_picked)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Rescan serial ports")
        refresh.connect("clicked", lambda *_: self.refresh_ports())
        for w in (self.port_entry, self.port_list, refresh):
            port_box.append(w)
        self.row(g, 0, "Device (-r)", port_box)
        self.register("port", self.port_entry)
        self.refresh_ports()

        self.row(g, 1, "Baud rate (-s)", Choice(int_choices(BAUD_RATES)), "baud")
        self.row(g, 2, "Data bits", Choice(int_choices([5, 6, 7, 8])), "data_bits")
        self.row(g, 3, "Stop bits", Choice(int_choices([1, 2])), "stop_bits")
        self.row(g, 4, "Parity", Choice(PARITY), "serial_parity")
        self.row(g, 5, "Handshake", Choice(HANDSHAKE), "serial_handshake")
        self.row(g, 6, "RTS state", Choice(LINE_STATE), "rts_state")
        self.row(g, 7, "DTR state", Choice(LINE_STATE), "dtr_state")

        # --- PTT / DCD ---
        g = self.section("PTT / DCD")
        self.row(g, 0, "PTT type (-P)", Choice(PTT_TYPES), "ptt_type")
        self.row(g, 1, "PTT device (-p)", Gtk.Entry(placeholder_text="e.g. /dev/ttyUSB1 or GPIO pin"), "ptt_path")
        self.row(g, 2, "DCD type (-D)", Choice(DCD_TYPES), "dcd_type")
        self.row(g, 3, "DCD device (-d)", Gtk.Entry(), "dcd_path")

        # --- Network ---
        g = self.section("rigctld network")
        self.row(g, 0, "Listen address (-T)", Choice(LISTEN_ADDRS), "listen")
        port = Gtk.SpinButton.new_with_range(1, 65535, 1)
        port.set_value(4532)
        self.row(g, 1, "TCP port (-t)", port, "tcp_port")

        # --- Timing / advanced ---
        g = self.section("Timing & advanced  (0 = rig default)")
        for i, (label, name, hi) in enumerate([
            ("Timeout (ms)", "timeout", 10000),
            ("Retries", "retry", 20),
            ("Write delay (ms)", "write_delay", 1000),
            ("Post-write delay (ms)", "post_write_delay", 1000),
            ("Poll interval (ms)", "poll_interval", 10000),
        ]):
            self.row(g, i, label, Gtk.SpinButton.new_with_range(0, hi, 1), name)
        self.row(g, 5, "Verbosity (-v)", Choice(VERBOSITY, 2), "verbose")
        self.row(g, 6, "VFO mode (-o)", Gtk.CheckButton(label="Enable VFO mode"), "vfo_mode")
        self.row(g, 7, "Extra arguments", Gtk.Entry(placeholder_text="e.g. -C serial_speed=... --no-restore-ai"), "extra")

    # ------------------------------------------------------------ helpers
    def reload_models(self):
        rigctl = find_tool("rigctl", self.val("bin_dir"))
        items, err = load_rig_models(rigctl)
        if err:
            self.log(err)
            items = [("Hamlib Dummy  [1]", 1), ("Hamlib NET rigctl  [2]", 2)]
        else:
            self.log(f"Loaded {len(items)} rigs from {rigctl}")
        current = self.val("model")
        want = self.pending_model if self.pending_model is not None else current
        if want is None:
            want = 1
        self._loading = True
        self.fields["model"].set_items(items, want)
        self._loading = False
        self.pending_model = None
        self.update_preview()

    def refresh_ports(self):
        ports = detect_ports()
        model = self.port_list.get_model()
        model.splice(0, model.get_n_items(), ["Detected ports…"] + ports)
        self.port_list.set_selected(0)

    def on_port_picked(self, dd, _p):
        idx = dd.get_selected()
        if idx > 0:
            self.port_entry.set_text(dd.get_model().get_string(idx))

    def val(self, name):
        w = self.fields[name]
        if isinstance(w, Choice):
            return w.value()
        if isinstance(w, Gtk.Entry):
            return w.get_text().strip()
        if isinstance(w, Gtk.SpinButton):
            return int(w.get_value())
        if isinstance(w, Gtk.CheckButton):
            return w.get_active()

    def set_val(self, name, v):
        w = self.fields.get(name)
        if w is None or v is None and not isinstance(w, Choice):
            return
        if isinstance(w, Choice):
            w.set_value(v)
        elif isinstance(w, Gtk.Entry):
            w.set_text(str(v))
        elif isinstance(w, Gtk.SpinButton):
            w.set_value(float(v))
        elif isinstance(w, Gtk.CheckButton):
            w.set_active(bool(v))

    def build_args(self):
        a = [find_tool("rigctld", self.val("bin_dir")) or "rigctld", "-m", str(self.val("model"))]
        if self.val("port"):
            a += ["-r", self.val("port")]
        if self.val("baud"):
            a += ["-s", str(self.val("baud"))]
        if self.val("ptt_type"):
            a += ["-P", self.val("ptt_type")]
        if self.val("ptt_path"):
            a += ["-p", self.val("ptt_path")]
        if self.val("dcd_type"):
            a += ["-D", self.val("dcd_type")]
        if self.val("dcd_path"):
            a += ["-d", self.val("dcd_path")]
        a += ["-T", self.val("listen"), "-t", str(self.val("tcp_port"))]
        for key in ("data_bits", "stop_bits", "serial_parity", "serial_handshake",
                    "rts_state", "dtr_state"):
            if self.val(key) is not None:
                a += ["-C", f"{key}={self.val(key)}"]
        for key in ("timeout", "retry", "write_delay", "post_write_delay", "poll_interval"):
            if self.val(key):
                a += ["-C", f"{key}={self.val(key)}"]
        a += ["-v"] * self.val("verbose")
        if self.val("vfo_mode"):
            a.append("-o")
        if self.val("extra"):
            try:
                a += shlex.split(self.val("extra"))
            except ValueError:
                pass
        return a

    def changed(self, *_):
        if not self._loading:
            self.update_preview()

    def update_preview(self):
        self.preview.set_text(shlex.join(self.build_args()))

    def log(self, text):
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, text if text.endswith("\n") else text + "\n")
        extra = self.log_buf.get_line_count() - MAX_LOG_LINES
        if extra > 0:
            self.log_buf.delete(self.log_buf.get_start_iter(),
                                self.log_buf.get_iter_at_line(extra))
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_to_mark(mark, 0.0, False, 0.0, 0.0)
        self.log_buf.delete_mark(mark)

    # ------------------------------------------------------------- process
    def on_toggle(self, *_):
        self.stop() if self.running else self.start()

    def running_pid(self):
        if self.popen:
            self.popen.poll()  # reap if it exited while the GUI is open
        try:
            with open(PID_FILE) as f:
                pid = int(f.read().strip())
            with open(f"/proc/{pid}/comm") as f:
                comm = f.read().strip()
        except (OSError, ValueError):
            return None
        return pid if comm.startswith("rigctld") else None

    def start(self):
        if self.svc_active:
            self.log("The rigctld service is running and holds the port. Remove it, or run "
                     "`systemctl --user stop rigctld`, before starting a test instance.")
            return
        args = self.build_args()
        self.save_config()
        os.makedirs(STATE_DIR, exist_ok=True)
        try:
            self.log_offset = os.path.getsize(LOG_FILE)
        except OSError:
            self.log_offset = 0
        try:
            with open(LOG_FILE, "ab") as logf:
                logf.write(f"$ {shlex.join(args)}\n".encode())
                logf.flush()
                # Detached: own session, output to a file, so it survives the GUI closing
                self.popen = subprocess.Popen(
                    args, stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT,
                    start_new_session=True, close_fds=True)
        except OSError as e:
            self.log(f"Failed to start rigctld: {e}")
            return
        with open(PID_FILE, "w") as f:
            f.write(str(self.popen.pid))
        self.set_running(True, self.popen.pid)

    def stop(self):
        pid = self.running_pid()
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError as e:
                self.log(f"Could not stop pid {pid}: {e}")

    def tick(self):
        """Tail the log file and track whether rigctld is still alive."""
        try:
            size = os.path.getsize(LOG_FILE)
            if size < self.log_offset:
                self.log_offset = 0
            if size > self.log_offset:
                with open(LOG_FILE, "rb") as f:
                    f.seek(self.log_offset)
                    chunk = f.read()
                self.log_offset += len(chunk)
                self.log(chunk.decode(errors="replace").rstrip("\n"))
        except OSError:
            pass
        self._svc_ticks += 1
        if self._svc_ticks % 4 == 0:
            self.refresh_service()
        pid = self.running_pid()
        if bool(pid) != self.running:
            if not pid:
                self.log("rigctld has exited")
            self.set_running(bool(pid), pid)
        return True

    # ------------------------------------------------------------- service
    def sysctl(self, *args, quiet=False):
        try:
            return subprocess.run(["systemctl", "--user", *args], capture_output=True,
                                  text=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e:
            if not quiet:
                self.log(f"systemctl failed: {e}")
            return None

    def refresh_service(self):
        installed = os.path.exists(UNIT_PATH)
        active = False
        if installed:
            r = self.sysctl("is-active", SERVICE_NAME, quiet=True)
            active = bool(r) and r.stdout.strip() == "active"
        self.svc_installed, self.svc_active = installed, active
        self.svc_label.set_text("Service: " + ("running" if active else
                                               "installed, not running" if installed else
                                               "not installed"))
        self.svc_install_btn.set_label("Update service" if installed else "Install service")
        self.svc_remove_btn.set_sensitive(installed)

    def unit_text(self, args):
        esc = [a.replace("%", "%%").replace("$", "$$") for a in args]
        return (
            "[Unit]\n"
            "Description=Hamlib rigctld (managed by rigctld-gui)\n"
            "After=network.target\n"
            "\n"
            "[Service]\n"
            "Type=simple\n"
            f"ExecStart={shlex.join(esc)}\n"
            "Restart=always\n"
            "RestartSec=5\n"
            "\n"
            "[Install]\n"
            "WantedBy=default.target\n"
        )

    def install_service(self):
        args = self.build_args()
        if not os.path.isabs(args[0]):
            self.log("rigctld was not found. Set the Hamlib bin dir first (systemd needs a full path).")
            return
        if self.running_pid():
            self.log("Stopping the test instance so the service can take the port...")
            self.stop()
            for _ in range(30):
                if not self.running_pid():
                    break
                time.sleep(0.1)
        self.save_config()
        try:
            os.makedirs(UNIT_DIR, exist_ok=True)
            with open(UNIT_PATH, "w") as f:
                f.write(self.unit_text(args))
        except OSError as e:
            self.log(f"Could not write {UNIT_PATH}: {e}")
            return
        for cmd in (["daemon-reload"], ["enable", SERVICE_NAME], ["restart", SERVICE_NAME]):
            r = self.sysctl(*cmd)
            if r is None or r.returncode != 0:
                err = (r.stderr if r else "").strip()
                self.log(f"systemctl --user {' '.join(cmd)} failed: {err}")
                break
        else:
            self.log("Service installed, enabled and started. Logs: journalctl --user -u rigctld")
        self.refresh_service()

    def remove_service(self):
        self.sysctl("disable", "--now", SERVICE_NAME)
        try:
            os.remove(UNIT_PATH)
        except OSError:
            pass
        self.sysctl("daemon-reload")
        self.log("Service removed")
        self.refresh_service()

    def set_running(self, running, pid=None):
        self.running = running
        self.start_btn.set_label("Stop rigctld" if running else "Start rigctld")
        if running:
            self.start_btn.remove_css_class("suggested-action")
            self.start_btn.add_css_class("destructive-action")
        else:
            self.start_btn.remove_css_class("destructive-action")
            self.start_btn.add_css_class("suggested-action")
        self.status.set_text(f"Running (pid {pid})" if running and pid else "Running" if running else "Stopped")
        self.settings_box.set_sensitive(not running)

    def on_test(self, *_):
        host = self.val("listen")
        host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
        target = f"[{host}]:{self.val('tcp_port')}" if ":" in host else f"{host}:{self.val('tcp_port')}"
        args = [find_tool("rigctl", self.val("bin_dir")) or "rigctl", "-m", "2", "-r", target, "f"]
        self.log(f"$ {shlex.join(args)}")
        try:
            p = Gio.Subprocess.new(args, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        except GLib.Error as e:
            self.log(f"Test failed: {e.message}")
            return

        def done(proc, res):
            try:
                _, out, _ = proc.communicate_utf8_finish(res)
                self.log(f"Frequency: {out.strip()} Hz" if proc.get_exit_status() == 0
                         else f"Test failed: {out.strip()}")
            except GLib.Error as e:
                self.log(f"Test failed: {e.message}")

        p.communicate_utf8_async(None, None, done)

    def on_copy(self, *_):
        self.get_clipboard().set(shlex.join(self.build_args()))

    # -------------------------------------------------------------- config
    def save_config(self):
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            cfg = {k: self.val(k) for k in self.fields}
            if cfg.get("model") is None:
                cfg["model"] = self.pending_model
            json.dump(cfg, f, indent=2)

    def load_config(self):
        try:
            with open(CONFIG_PATH) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        self.pending_model = data.get("model")
        for k, v in data.items():
            self.set_val(k, v)

    def on_close(self, *_):
        self.save_config()  # rigctld is intentionally left running
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self):
        win = self.props.active_window or MainWindow(self)
        win.present()


if __name__ == "__main__":
    App().run(None)
