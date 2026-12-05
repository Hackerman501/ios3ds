#!/usr/bin/env python3
"""
Cydia Repository Management Tool

Provides CLI and programmatic interface for managing Cydia/APT repositories
on ios3ds. Supports adding, removing, enabling/disabling, and verifying repos.
"""

import argparse
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

SOURCES_DIR = "/etc/apt/sources.list.d"
MAIN_SOURCES = "/etc/apt/sources.list"
CYDIA_CACHE = "/var/mobile/Library/Caches/com.saurik.Cydia"
SOURCES_LIST_SYMLINK = os.path.join(CYDIA_CACHE, "sources.list")
DEFAULT_SOURCES = [
    ("Telesphoreo", "http://apt.saurik.com/ ios/550.52 main"),
    ("BigBoss", "http://apt.thebigboss.org/repofiles/cydia/ main"),
    # ModMyi, ZodTTD, repo666.ultrasn0w.com are dead - pointed to localhost in /etc/hosts
]


class RepoManager:
    def __init__(self, verbose=False):
        self.verbose = verbose
        Path(SOURCES_DIR).mkdir(parents=True, exist_ok=True)
        Path(CYDIA_CACHE).mkdir(parents=True, exist_ok=True)

    def log(self, msg):
        if self.verbose:
            print(msg, flush=True)

    def _run_cmd(self, cmd, timeout=30):
        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=timeout
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "timeout"
        except Exception as e:
            return -1, "", str(e)

    def list_repos(self):
        """List all configured repositories."""
        repos = []

        # Main sources.list
        if os.path.exists(MAIN_SOURCES):
            with open(MAIN_SOURCES) as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if line and not line.startswith("#"):
                        repos.append({
                            "source": "main",
                            "file": "sources.list",
                            "line": line_num,
                            "raw": line,
                            "enabled": True
                        })

        # Sources in sources.list.d
        for fname in sorted(os.listdir(SOURCES_DIR)):
            fpath = os.path.join(SOURCES_DIR, fname)
            if not fname.endswith(".list"):
                continue
            try:
                with open(fpath) as f:
                    for line_num, line in enumerate(f, 1):
                        line = line.strip()
                        if line and not line.startswith("#"):
                            repos.append({
                                "source": fname[:-5],
                                "file": fname,
                                "line": line_num,
                                "raw": line,
                                "enabled": True
                            })
                        elif line.startswith("# "):
                            # Disabled repo
                            repos.append({
                                "source": fname[:-5],
                                "file": fname,
                                "line": line_num,
                                "raw": line[2:].strip(),
                                "enabled": False
                            })
            except Exception as e:
                self.log(f"Error reading {fpath}: {e}")

        return repos

    def add_repo(self, name, uri, components="main", enabled=True):
        """Add a new repository."""
        # Sanitize name for filename
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", name)
        fpath = os.path.join(SOURCES_DIR, f"{safe_name}.list")

        # Build source line
        if " " in uri and not uri.startswith("http"):
            # Already formatted as "uri component1 component2..."
            line = uri
        else:
            line = f"{uri} {components}"

        if not enabled:
            line = f"# {line}"

        content = f"# {name}\n{line}\n"

        try:
            with open(fpath, "w") as f:
                f.write(content)
            self.log(f"Added repository '{name}' to {fpath}")
            return True
        except Exception as e:
            self.log(f"Failed to add repository: {e}")
            return False

    def remove_repo(self, name):
        """Remove a repository by name."""
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", name)
        fpath = os.path.join(SOURCES_DIR, f"{safe_name}.list")

        if os.path.exists(fpath):
            try:
                os.remove(fpath)
                self.log(f"Removed repository '{name}' ({fpath})")
                return True
            except Exception as e:
                self.log(f"Failed to remove repository: {e}")
                return False

        # Check main sources.list
        if os.path.exists(MAIN_SOURCES):
            with open(MAIN_SOURCES) as f:
                lines = f.readlines()

            new_lines = []
            removed = False
            for line in lines:
                if name in line and not line.strip().startswith("#"):
                    removed = True
                    continue
                new_lines.append(line)

            if removed:
                try:
                    with open(MAIN_SOURCES, "w") as f:
                        f.writelines(new_lines)
                    self.log(f"Removed repository '{name}' from sources.list")
                    return True
                except Exception as e:
                    self.log(f"Failed to remove from sources.list: {e}")

        self.log(f"Repository '{name}' not found")
        return False

    def enable_repo(self, name, enabled=True):
        """Enable or disable a repository."""
        repos = self.list_repos()
        target = None
        for repo in repos:
            if repo["source"] == name or name in repo["raw"]:
                target = repo
                break

        if not target:
            self.log(f"Repository '{name}' not found")
            return False

        fpath = os.path.join(SOURCES_DIR, target["file"])
        if target["file"] == "sources.list":
            fpath = MAIN_SOURCES

        try:
            with open(fpath) as f:
                lines = f.readlines()

            # Find and modify the line
            for i, line in enumerate(lines):
                if i + 1 == target["line"]:
                    stripped = line.strip()
                    if enabled and stripped.startswith("# "):
                        lines[i] = stripped[2:] + "\n"
                    elif not enabled and not stripped.startswith("#"):
                        lines[i] = f"# {stripped}\n"
                    break

            with open(fpath, "w") as f:
                f.writelines(lines)

            self.log(f"{'Enabled' if enabled else 'Disabled'} repository '{name}'")
            return True
        except Exception as e:
            self.log(f"Failed to update repository: {e}")
            return False

    def verify_repo(self, name=None):
        """Verify repository accessibility by running apt-get update."""
        self.log("Running apt-get update to verify repositories...")
        rc, out, err = self._run_cmd("apt-get update 2>&1", timeout=120)

        if rc == 0:
            self.log("All repositories verified successfully")
            return True, []

        # Parse errors
        errors = []
        for line in err.splitlines() + out.splitlines():
            if "Failed to fetch" in line or "Could not resolve" in line or "Connection refused" in line:
                errors.append(line.strip())

        if name:
            errors = [e for e in errors if name in e]

        return len(errors) == 0, errors

    def refresh(self):
        """Refresh package lists."""
        self.log("Refreshing package lists...")
        rc, out, err = self._run_cmd("apt-get update", timeout=120)
        if rc == 0:
            self.log("Refresh completed successfully")
            return True
        else:
            self.log(f"Refresh failed: {err}")
            return False

    def get_repo_info(self, name):
        """Get detailed information about a repository."""
        repos = self.list_repos()
        for repo in repos:
            if repo["source"] == name or name in repo["raw"]:
                return repo
        return None

    def export_repos(self, output_file):
        """Export repository list to a file (for backup/sharing)."""
        repos = self.list_repos()
        data = {
            "repositories": [
                {
                    "name": r["source"],
                    "uri": r["raw"].split()[0] if r["raw"].split() else "",
                    "components": " ".join(r["raw"].split()[1:]) if len(r["raw"].split()) > 1 else "main",
                    "enabled": r["enabled"],
                    "file": r["file"]
                }
                for r in repos
            ]
        }
        try:
            with open(output_file, "w") as f:
                json.dump(data, f, indent=2)
            self.log(f"Exported {len(repos)} repositories to {output_file}")
            return True
        except Exception as e:
            self.log(f"Failed to export: {e}")
            return False

    def import_repos(self, input_file, replace=False):
        """Import repository list from a file."""
        try:
            with open(input_file) as f:
                data = json.load(f)
        except Exception as e:
            self.log(f"Failed to read import file: {e}")
            return False

        if replace:
            # Remove all non-default repos
            for fname in os.listdir(SOURCES_DIR):
                if fname not in ["cydia.list"]:  # Keep Cydia's own
                    try:
                        os.remove(os.path.join(SOURCES_DIR, fname))
                    except Exception:
                        pass

        imported = 0
        for repo in data.get("repositories", []):
            if self.add_repo(repo["name"], repo["uri"], repo.get("components", "main"), repo.get("enabled", True)):
                imported += 1

        self.log(f"Imported {imported} repositories")
        return imported > 0

    def sync_cydia_sources(self):
        """Sync the Cydia sources.list symlink to our managed sources."""
        # Cydia expects a symlink at /var/mobile/Library/Caches/com.saurik.Cydia/sources.list
        # pointing to /etc/apt/sources.list.d/cydia.list
        cydia_list = os.path.join(SOURCES_DIR, "cydia.list")

        # Combine all enabled repos into cydia.list
        repos = self.list_repos()
        enabled_lines = []
        for repo in repos:
            if repo["enabled"]:
                enabled_lines.append(repo["raw"])

        try:
            with open(cydia_list, "w") as f:
                f.write("# Cydia sources - managed by ios3ds\n")
                f.write("# Edit via ios3ds-cydia-repo or Sources > Edit in Cydia\n")
                for line in enabled_lines:
                    f.write(line + "\n")

            # Ensure symlink exists
            if os.path.islink(SOURCES_LIST_SYMLINK):
                os.remove(SOURCES_LIST_SYMLINK)
            elif os.path.exists(SOURCES_LIST_SYMLINK):
                os.remove(SOURCES_LIST_SYMLINK)

            os.symlink(cydia_list, SOURCES_LIST_SYMLINK)
            self.log(f"Synced Cydia sources ({len(enabled_lines)} enabled repos)")
            return True
        except Exception as e:
            self.log(f"Failed to sync Cydia sources: {e}")
            return False


def main():
    ap = argparse.ArgumentParser(description="Cydia Repository Management Tool")
    ap.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    sub = ap.add_subparsers(dest="cmd", required=True)

    # list
    sub.add_parser("list", help="List all repositories")

    # add
    add_p = sub.add_parser("add", help="Add a repository")
    add_p.add_argument("name", help="Repository name")
    add_p.add_argument("uri", help="Repository URI (e.g., http://apt.example.com/ main)")
    add_p.add_argument("--disabled", action="store_true", help="Add as disabled")

    # remove
    remove_p = sub.add_parser("remove", help="Remove a repository")
    remove_p.add_argument("name", help="Repository name")

    # enable/disable
    enable_p = sub.add_parser("enable", help="Enable a repository")
    enable_p.add_argument("name", help="Repository name")
    disable_p = sub.add_parser("disable", help="Disable a repository")
    disable_p.add_argument("name", help="Repository name")

    # verify
    verify_p = sub.add_parser("verify", help="Verify repository accessibility")
    verify_p.add_argument("name", nargs="?", help="Specific repository to verify")

    # refresh
    sub.add_parser("refresh", help="Refresh package lists (apt-get update)")

    # info
    info_p = sub.add_parser("info", help="Get repository details")
    info_p.add_argument("name", help="Repository name")

    # export
    export_p = sub.add_parser("export", help="Export repositories to JSON")
    export_p.add_argument("output", help="Output file path")

    # import
    import_p = sub.add_parser("import", help="Import repositories from JSON")
    import_p.add_argument("input", help="Input file path")
    import_p.add_argument("--replace", action="store_true", help="Replace existing repos")

    # sync
    sub.add_parser("sync", help="Sync with Cydia's sources.list")

    args = ap.parse_args()

    mgr = RepoManager(verbose=args.verbose)

    if args.cmd == "list":
        repos = mgr.list_repos()
        if not repos:
            print("No repositories configured")
            return
        for r in repos:
            status = "✓" if r["enabled"] else "✗"
            print(f"  {status} {r['source']:20s}  {r['raw']}  ({r['file']}:{r['line']})")

    elif args.cmd == "add":
        if not mgr.add_repo(args.name, args.uri, enabled=not args.disabled):
            sys.exit(1)
        mgr.sync_cydia_sources()

    elif args.cmd == "remove":
        if not mgr.remove_repo(args.name):
            sys.exit(1)
        mgr.sync_cydia_sources()

    elif args.cmd == "enable":
        if not mgr.enable_repo(args.name, True):
            sys.exit(1)
        mgr.sync_cydia_sources()

    elif args.cmd == "disable":
        if not mgr.enable_repo(args.name, False):
            sys.exit(1)
        mgr.sync_cydia_sources()

    elif args.cmd == "verify":
        ok, errors = mgr.verify_repo(args.name)
        if ok:
            print("All repositories verified successfully")
        else:
            print("Repository verification failed:")
            for err in errors:
                print(f"  {err}")
            sys.exit(1)

    elif args.cmd == "refresh":
        if not mgr.refresh():
            sys.exit(1)

    elif args.cmd == "info":
        info = mgr.get_repo_info(args.name)
        if info:
            print(json.dumps(info, indent=2))
        else:
            print(f"Repository '{args.name}' not found")
            sys.exit(1)

    elif args.cmd == "export":
        if not mgr.export_repos(args.output):
            sys.exit(1)

    elif args.cmd == "import":
        if not mgr.import_repos(args.input, args.replace):
            sys.exit(1)
        mgr.sync_cydia_sources()

    elif args.cmd == "sync":
        if not mgr.sync_cydia_sources():
            sys.exit(1)


if __name__ == "__main__":
    main()