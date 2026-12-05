#!/usr/bin/env python3
"""
Cydia Package Update Notification Daemon

Monitors APT sources for package updates and notifies the user via
SpringBoard notifications. Runs as a launch daemon on iOS.
"""

import argparse
import json
import os
import plistlib
import signal
import subprocess
import sys
import time
from pathlib import Path

DAEMON_LABEL = "com.ios3ds.cydia-updates"
PLIST_PATH = "/System/Library/LaunchDaemons/com.ios3ds.cydia-updates.plist"
STATE_FILE = "/var/mobile/Library/Caches/com.ios3ds.cydia-updates/state.json"
CACHE_DIR = "/var/mobile/Library/Caches/com.ios3ds.cydia-updates"
SOURCES_LIST = "/etc/apt/sources.list.d/cydia.list"
LOG_FILE = "/var/log/cydia-updates.log"

DEFAULT_INTERVAL = 3600  # 1 hour
MIN_INTERVAL = 300  # 5 minutes


class UpdateDaemon:
    def __init__(self, interval=DEFAULT_INTERVAL, once=False, notify=True, verbose=False):
        self.interval = interval
        self.once = once
        self.notify = notify
        self.verbose = verbose
        self.running = True
        self.state = self._load_state()

        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

    def _signal_handler(self, signum, frame):
        self.log(f"Received signal {signum}, shutting down")
        self.running = False

    def log(self, msg):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] {msg}"
        if self.verbose:
            print(line, flush=True)
        try:
            with open(LOG_FILE, "a") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def _load_state(self):
        try:
            Path(CACHE_DIR).mkdir(parents=True, exist_ok=True)
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE) as f:
                    return json.load(f)
        except Exception as e:
            self.log(f"Failed to load state: {e}")
        return {"last_check": 0, "known_updates": {}}

    def _save_state(self):
        try:
            self.state["last_check"] = time.time()
            with open(STATE_FILE, "w") as f:
                json.dump(self.state, f)
        except Exception as e:
            self.log(f"Failed to save state: {e}")

    def _run_cmd(self, cmd, timeout=60):
        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=timeout
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "timeout"
        except Exception as e:
            return -1, "", str(e)

    def _parse_apt_policy(self):
        """Parse `apt-cache policy` output to find upgradable packages."""
        rc, out, err = self._run_cmd("apt-cache policy")
        if rc != 0:
            self.log(f"apt-cache policy failed: {err}")
            return {}

        updates = {}
        current_pkg = None
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.endswith(":") and not line.startswith(" "):
                current_pkg = line[:-1]
                updates[current_pkg] = {"installed": None, "candidate": None, "versions": []}
            elif current_pkg and line.startswith("Installed:"):
                updates[current_pkg]["installed"] = line.split(":", 1)[1].strip()
            elif current_pkg and line.startswith("Candidate:"):
                updates[current_pkg]["candidate"] = line.split(":", 1)[1].strip()
            elif current_pkg and line.startswith("Version table:"):
                pass
            elif current_pkg and line and line[0].isdigit():
                parts = line.split()
                if len(parts) >= 2:
                    updates[current_pkg]["versions"].append({
                        "version": parts[0],
                        "source": " ".join(parts[1:])
                    })

        # Filter to only packages with upgrades available
        upgradable = {}
        for pkg, info in updates.items():
            if info["installed"] and info["candidate"] and info["installed"] != info["candidate"]:
                if info["candidate"] != "(none)":
                    upgradable[pkg] = info

        return upgradable

    def _get_package_info(self, pkg_name):
        """Get detailed info about a package from apt-cache show."""
        rc, out, err = self._run_cmd(f"apt-cache show '{pkg_name}'")
        if rc != 0:
            return {}
        info = {}
        current_key = None
        for line in out.splitlines():
            if line.startswith(" "):
                if current_key:
                    info[current_key] += "\n" + line[1:]
            elif ":" in line:
                current_key, value = line.split(":", 1)
                info[current_key.strip()] = value.strip()
            else:
                current_key = None
        return info

    def _send_notification(self, title, message, identifier=None):
        """Send a notification via notifyd (SpringBoard)."""
        if not self.notify:
            return
        try:
            # Use notify_post with a custom payload
            # This writes to the Darwin notify system which SpringBoard monitors
            import ctypes
            libc = ctypes.CDLL("/usr/lib/libc.dylib")
            notify_post = libc.notify_post
            notify_post.argtypes = [ctypes.c_char_p]
            notify_post.restype = ctypes.c_int

            # Post a notification that the Cydia UI can pick up
            notify_name = f"com.ios3ds.cydia.updates.{identifier or 'available'}"
            notify_post(notify_name.encode())

            # Also write to a file that a UI extension can read
            notify_file = f"/var/mobile/Library/Caches/com.ios3ds.cydia-updates/notify_{identifier or 'updates'}.json"
            Path(notify_file).parent.mkdir(parents=True, exist_ok=True)
            with open(notify_file, "w") as f:
                json.dump({
                    "title": title,
                    "message": message,
                    "timestamp": time.time(),
                    "identifier": identifier
                }, f)
        except Exception as e:
            self.log(f"Failed to send notification: {e}")

    def check_updates(self):
        self.log("Checking for package updates...")

        # Update package lists
        rc, out, err = self._run_cmd("apt-get update")
        if rc != 0:
            self.log(f"apt-get update failed: {err}")
            return

        # Get upgradable packages
        upgradable = self._parse_apt_policy()

        if not upgradable:
            self.log("No updates available")
            self._save_state()
            return

        self.log(f"Found {len(upgradable)} upgradable packages")

        # Check for new updates since last check
        known = self.state.get("known_updates", {})
        new_updates = []

        for pkg, info in upgradable.items():
            pkg_key = f"{pkg}:{info['candidate']}"
            if pkg_key not in known:
                new_updates.append((pkg, info))
                known[pkg_key] = {
                    "package": pkg,
                    "installed": info["installed"],
                    "candidate": info["candidate"],
                    "first_seen": time.time()
                }

        if new_updates:
            self.log(f"{len(new_updates)} new updates since last check")

            # Get detailed info for new updates
            details = []
            for pkg, info in new_updates:
                pkg_info = self._get_package_info(pkg)
                details.append({
                    "package": pkg,
                    "installed_version": info["installed"],
                    "available_version": info["candidate"],
                    "description": pkg_info.get("Description", "").split("\n")[0] if pkg_info.get("Description") else "",
                    "size": pkg_info.get("Installed-Size", "unknown"),
                    "section": pkg_info.get("Section", "unknown")
                })

            # Send notification
            if len(details) == 1:
                d = details[0]
                self._send_notification(
                    "Cydia Update Available",
                    f"{d['package']} {d['installed_version']} → {d['available_version']}",
                    identifier=d["package"]
                )
            else:
                pkg_list = ", ".join(d["package"] for d in details[:5])
                more = f" and {len(details) - 5} more" if len(details) > 5 else ""
                self._send_notification(
                    "Cydia Updates Available",
                    f"{len(details)} packages can be upgraded: {pkg_list}{more}",
                    identifier="multiple"
                )

            # Store detailed info for UI
            notify_file = "/var/mobile/Library/Caches/com.ios3ds.cydia-updates/updates.json"
            Path(notify_file).parent.mkdir(parents=True, exist_ok=True)
            with open(notify_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "updates": details
                }, f, indent=2)

            self.state["known_updates"] = known

        self._save_state()

    def run(self):
        self.log(f"Starting Cydia update daemon (interval={self.interval}s, once={self.once})")

        while self.running:
            self.check_updates()

            if self.once:
                break

            # Sleep in small increments to allow signal handling
            slept = 0
            while slept < self.interval and self.running:
                time.sleep(min(10, self.interval - slept))
                slept += 10

        self.log("Daemon stopped")


def install_daemon(interval=DEFAULT_INTERVAL):
    """Install the launch daemon plist."""
    plist = {
        "Label": DAEMON_LABEL,
        "ProgramArguments": [
            "/usr/bin/python3",
            "/usr/libexec/ios3ds-cydia-update-daemon",
            "--interval", str(interval)
        ],
        "RunAtLoad": True,
        "KeepAlive": {
            "SuccessfulExit": False,
            "Crashed": True
        },
        "StandardOutPath": LOG_FILE,
        "StandardErrorPath": LOG_FILE,
        "UserName": "root",
        "StartInterval": interval
    }

    Path(PLIST_PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(PLIST_PATH, "wb") as f:
        plistlib.dump(plist, f)

    # Load the daemon
    subprocess.run(["launchctl", "load", PLIST_PATH], check=False)
    print(f"Installed and loaded {DAEMON_LABEL}")


def uninstall_daemon():
    """Uninstall the launch daemon."""
    subprocess.run(["launchctl", "unload", PLIST_PATH], check=False)
    try:
        os.remove(PLIST_PATH)
    except FileNotFoundError:
        pass
    print(f"Uninstalled {DAEMON_LABEL}")


def main():
    ap = argparse.ArgumentParser(description="Cydia Package Update Notification Daemon")
    ap.add_argument("--interval", type=int, default=DEFAULT_INTERVAL,
                    help=f"Check interval in seconds (default: {DEFAULT_INTERVAL}, min: {MIN_INTERVAL})")
    ap.add_argument("--once", action="store_true", help="Run once and exit")
    ap.add_argument("--no-notify", action="store_true", help="Disable notifications")
    ap.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    ap.add_argument("--install", action="store_true", help="Install as launch daemon")
    ap.add_argument("--uninstall", action="store_true", help="Uninstall launch daemon")

    args = ap.parse_args()

    if args.interval < MIN_INTERVAL:
        print(f"Interval must be at least {MIN_INTERVAL} seconds", file=sys.stderr)
        sys.exit(1)

    if args.install:
        install_daemon(args.interval)
        return

    if args.uninstall:
        uninstall_daemon()
        return

    daemon = UpdateDaemon(
        interval=args.interval,
        once=args.once,
        notify=not args.no_notify,
        verbose=args.verbose
    )
    daemon.run()


if __name__ == "__main__":
    main()