#!/usr/bin/env python3
"""
Substrate Tweak Compatibility Database

Maintains a database of Substrate tweaks and their compatibility with
iOS 4.2.1 on ios3ds. Supports querying, adding, and updating entries.
"""

import argparse
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any

DB_PATH = "/var/mobile/Library/Cydia/ios3ds-substrate-compat.json"
BUILTIN_DB_PATH = "/usr/share/ios3ds/substrate-compat.json"

# Built-in compatibility data for well-known tweaks
BUILTIN_COMPAT = {
    "com.saurik.substrate.safemode": {
        "name": "Substrate Safe Mode",
        "version": "0.9.6001",
        "compatible": True,
        "ios_min": "2.0",
        "ios_max": "4.2.1",
        "notes": "Essential Substrate component, pre-installed",
        "category": "System",
        "author": "Jay Freeman (saurik)",
        "source": "Telesphoreo"
    },
    "com.skyglow.tlsfix": {
        "name": "TLSFix",
        "version": "1.3",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "TLS 1.2/1.3 support for iOS 4.2.1. Works in sandboxed apps via /usr/lib copies. Pre-installed.",
        "category": "Security",
        "author": "ObscureMosquito",
        "source": "GitHub"
    },
    "com.rpetrich.libstatusbar": {
        "name": "libstatusbar",
        "version": "0.9.8",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Status bar library for tweaks. Required by many status bar tweaks.",
        "category": "Library",
        "author": "Ryan Petrich",
        "source": "BigBoss"
    },
    "com.rpetrich.activator": {
        "name": "Activator",
        "version": "1.9.12",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Gesture/shortcut activation system. Works on 4.2.1.",
        "category": "System",
        "author": "Ryan Petrich",
        "source": "BigBoss"
    },
    "com.ashman.flashlight": {
        "name": "Flashlight",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Camera flash toggle. Works on 4.2.1.",
        "category": "Utilities",
        "author": "Ashman",
        "source": "BigBoss"
    },
    "com.modmyi.sbsettings": {
        "name": "SBSettings",
        "version": "5.3.1",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "System toggles in status bar. Daemon (sbsettingsd) runs via launchd.",
        "category": "System",
        "author": "ModMyi",
        "source": "ModMyi"
    },
    "com.exile90.opennotifier": {
        "name": "OpenNotifier",
        "version": "1.5",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Custom status bar icons for notifications.",
        "category": "UI",
        "author": "exile90",
        "source": "BigBoss"
    },
    "com.macciti.WinterBoard": {
        "name": "WinterBoard",
        "version": "2.5.2",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Theming engine. Requires respring. Works on 4.2.1.",
        "category": "Themes",
        "author": "Saurik",
        "source": "Telesphoreo"
    },
    "com.saurik.cyueue": {
        "name": "Cyueue",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Music queue management for iPod app.",
        "category": "Media",
        "author": "Jay Freeman (saurik)",
        "source": "Telesphoreo"
    },
    "com.bigboss.sbprofiles": {
        "name": "SBProfiles",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Profile switching for settings.",
        "category": "System",
        "author": "BigBoss",
        "source": "BigBoss"
    },
    "com.iphonehacks.3g-unrestrictor": {
        "name": "3G Unrestrictor",
        "version": "3.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Removes 3G restrictions. Requires CoreTelephony hooks.",
        "category": "Network",
        "author": "iPhoneHacks",
        "source": "BigBoss"
    },
    "com.rpetrich.fullforce": {
        "name": "FullForce",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Runs iPhone apps fullscreen on iPad. Not applicable to 3DS.",
        "category": "UI",
        "author": "Ryan Petrich",
        "source": "BigBoss"
    },
    "com.modmyi.folderenhancer": {
        "name": "FolderEnhancer",
        "version": "1.0",
        "compatible": False,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Requires iOS 4.3+ APIs. Incompatible with 4.2.1.",
        "category": "UI",
        "author": "ModMyi",
        "source": "ModMyi"
    },
    "com.ichitaso.quickdo": {
        "name": "QuickDo",
        "version": "1.0",
        "compatible": False,
        "ios_min": "5.0",
        "ios_max": "6.0",
        "notes": "Requires iOS 5+. Incompatible with 4.2.1.",
        "category": "UI",
        "author": "ichitaso",
        "source": "BigBoss"
    },
    "com.ebd.cylinder": {
        "name": "Cylinder",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "3D page transitions. Works on 4.2.1.",
        "category": "UI",
        "author": "EBD",
        "source": "BigBoss"
    },
    "com.guillermomontoya.barrel": {
        "name": "Barrel",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Page transition effects. Works on 4.2.1.",
        "category": "UI",
        "author": "Guillermo Montoya",
        "source": "BigBoss"
    },
    "com.rpetrich.displayrecorder": {
        "name": "Display Recorder",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "Screen recording. May have performance impact on 3DS hardware.",
        "category": "Utilities",
        "author": "Ryan Petrich",
        "source": "BigBoss"
    },
    "com.saurik.veency": {
        "name": "Veency",
        "version": "1.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "VNC server. Works on 4.2.1.",
        "category": "Network",
        "author": "Jay Freeman (saurik)",
        "source": "Telesphoreo"
    },
    "com.rob311.ifile": {
        "name": "iFile",
        "version": "2.0",
        "compatible": True,
        "ios_min": "4.0",
        "ios_max": "4.2.1",
        "notes": "File manager. Works on 4.2.1.",
        "category": "Utilities",
        "author": "rob311",
        "source": "BigBoss"
    },
    "com.modmyi.installous": {
        "name": "Installous",
        "version": "5.0",
        "compatible": False,
        "ios_min": "5.0",
        "ios_max": "6.0",
        "notes": "App installer (discontinued). Requires iOS 5+.",
        "category": "System",
        "author": "Hackulous",
        "source": "Hackulous"
    },
}


class CompatDatabase:
    def __init__(self, db_path=None, verbose=False):
        self.db_path = db_path or DB_PATH
        self.verbose = verbose
        self.data = self._load()

    def log(self, msg):
        if self.verbose:
            print(msg, flush=True)

    def _load(self) -> Dict[str, Any]:
        """Load database from disk, merging with built-in data."""
        data = {"tweaks": {}, "metadata": {"version": 1, "updated": 0}}

        # Start with built-in data
        data["tweaks"] = BUILTIN_COMPAT.copy()

        # Load user database if exists
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path) as f:
                    user_data = json.load(f)
                if "tweaks" in user_data:
                    # User entries override built-in
                    data["tweaks"].update(user_data["tweaks"])
                if "metadata" in user_data:
                    data["metadata"].update(user_data["metadata"])
                self.log(f"Loaded {len(user_data.get('tweaks', {}))} user entries from {self.db_path}")
            except Exception as e:
                self.log(f"Failed to load user database: {e}")

        # Also check builtin location
        if os.path.exists(BUILTIN_DB_PATH):
            try:
                with open(BUILTIN_DB_PATH) as f:
                    builtin_data = json.load(f)
                if "tweaks" in builtin_data:
                    data["tweaks"].update(builtin_data["tweaks"])
            except Exception:
                pass

        return data

    def _save(self):
        """Save user database to disk."""
        try:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            # Only save non-builtin entries
            user_tweaks = {}
            for k, v in self.data["tweaks"].items():
                if k not in BUILTIN_COMPAT or v != BUILTIN_COMPAT[k]:
                    user_tweaks[k] = v

            self.data["metadata"]["updated"] = int(__import__("time").time())
            with open(self.db_path, "w") as f:
                json.dump({"tweaks": user_tweaks, "metadata": self.data["metadata"]}, f, indent=2)
            self.log(f"Saved {len(user_tweaks)} user entries to {self.db_path}")
        except Exception as e:
            self.log(f"Failed to save database: {e}")

    def get(self, identifier: str) -> Optional[Dict]:
        """Get compatibility info for a tweak."""
        return self.data["tweaks"].get(identifier)

    def search(self, query: str = "", category: str = None, compatible: bool = None,
               author: str = None, source: str = None) -> List[Dict]:
        """Search tweaks with filters."""
        results = []
        query_lower = query.lower()

        for identifier, info in self.data["tweaks"].items():
            if query and query_lower not in identifier.lower() and \
               query_lower not in info.get("name", "").lower() and \
               query_lower not in info.get("notes", "").lower():
                continue
            if category and info.get("category", "").lower() != category.lower():
                continue
            if compatible is not None and info.get("compatible") != compatible:
                continue
            if author and author.lower() not in info.get("author", "").lower():
                continue
            if source and info.get("source", "").lower() != source.lower():
                continue

            result = info.copy()
            result["identifier"] = identifier
            results.append(result)

        return results

    def add(self, identifier: str, name: str, version: str, compatible: bool,
            ios_min: str = "4.0", ios_max: str = "4.2.1", notes: str = "",
            category: str = "Uncategorized", author: str = "Unknown", source: str = "Unknown") -> bool:
        """Add or update a tweak entry."""
        self.data["tweaks"][identifier] = {
            "name": name,
            "version": version,
            "compatible": compatible,
            "ios_min": ios_min,
            "ios_max": ios_max,
            "notes": notes,
            "category": category,
            "author": author,
            "source": source
        }
        self._save()
        return True

    def remove(self, identifier: str) -> bool:
        """Remove a tweak entry (only user-added)."""
        if identifier in BUILTIN_COMPAT:
            self.log(f"Cannot remove built-in entry: {identifier}")
            return False
        if identifier in self.data["tweaks"]:
            del self.data["tweaks"][identifier]
            self._save()
            return True
        return False

    def update_from_installed(self):
        """Scan installed packages and update database."""
        self.log("Scanning installed packages...")

        # Get list of installed packages from dpkg
        rc, out, err = self._run_cmd("dpkg -l 2>/dev/null | grep '^ii'")
        if rc != 0:
            self.log("Failed to get installed packages")
            return

        added = 0
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                pkg_id = parts[1]
                pkg_ver = parts[2]

                # Check if it's a Substrate tweak (has DynamicLibraries)
                rc2, out2, _ = self._run_cmd(f"dpkg -L {pkg_id} 2>/dev/null | grep -i dynamiclibraries")
                if rc2 == 0 and out2.strip():
                    # It's a tweak
                    if pkg_id not in self.data["tweaks"]:
                        # Try to get more info from control file
                        pkg_info = self._get_package_info(pkg_id)
                        self.add(
                            identifier=pkg_id,
                            name=pkg_info.get("Name", pkg_id),
                            version=pkg_ver,
                            compatible=True,  # Assume compatible if installed
                            notes=pkg_info.get("Description", "").split("\n")[0],
                            category=pkg_info.get("Section", "Uncategorized"),
                            author=pkg_info.get("Author", "Unknown"),
                            source=pkg_info.get("Source", "Unknown")
                        )
                        added += 1

        self.log(f"Added {added} new tweaks from installed packages")

    def _get_package_info(self, pkg_id: str) -> Dict[str, str]:
        """Get package info from dpkg status."""
        rc, out, _ = self._run_cmd(f"dpkg -s {pkg_id} 2>/dev/null")
        info = {}
        if rc == 0:
            for line in out.splitlines():
                if ":" in line:
                    key, val = line.split(":", 1)
                    info[key.strip()] = val.strip()
        return info

    def _run_cmd(self, cmd: str, timeout: int = 30):
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
            return result.returncode, result.stdout, result.stderr
        except Exception as e:
            return -1, "", str(e)

    def export(self, output_file: str) -> bool:
        """Export database to file."""
        try:
            with open(output_file, "w") as f:
                json.dump(self.data, f, indent=2)
            self.log(f"Exported database to {output_file}")
            return True
        except Exception as e:
            self.log(f"Failed to export: {e}")
            return False

    def get_categories(self) -> List[str]:
        """Get all unique categories."""
        cats = set()
        for info in self.data["tweaks"].values():
            cats.add(info.get("category", "Uncategorized"))
        return sorted(cats)

    def get_sources(self) -> List[str]:
        """Get all unique sources."""
        srcs = set()
        for info in self.data["tweaks"].values():
            srcs.add(info.get("source", "Unknown"))
        return sorted(srcs)

    def stats(self) -> Dict:
        """Get database statistics."""
        total = len(self.data["tweaks"])
        compatible = sum(1 for v in self.data["tweaks"].values() if v.get("compatible"))
        incompatible = total - compatible
        categories = self.get_categories()
        sources = self.get_sources()
        return {
            "total": total,
            "compatible": compatible,
            "incompatible": incompatible,
            "categories": len(categories),
            "sources": len(sources),
            "builtin": len(BUILTIN_COMPAT),
            "user_added": total - len(BUILTIN_COMPAT)
        }


def main():
    ap = argparse.ArgumentParser(description="Substrate Tweak Compatibility Database")
    ap.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    sub = ap.add_subparsers(dest="cmd", required=True)

    # get
    get_p = sub.add_parser("get", help="Get tweak compatibility info")
    get_p.add_argument("identifier", help="Tweak identifier (bundle ID)")

    # search
    search_p = sub.add_parser("search", help="Search tweaks")
    search_p.add_argument("query", nargs="?", default="", help="Search query")
    search_p.add_argument("--category", help="Filter by category")
    search_p.add_argument("--compatible", action="store_true", help="Only compatible tweaks")
    search_p.add_argument("--incompatible", action="store_true", help="Only incompatible tweaks")
    search_p.add_argument("--author", help="Filter by author")
    search_p.add_argument("--source", help="Filter by source")

    # add
    add_p = sub.add_parser("add", help="Add/update tweak entry")
    add_p.add_argument("identifier", help="Tweak identifier (bundle ID)")
    add_p.add_argument("name", help="Display name")
    add_p.add_argument("version", help="Version")
    add_p.add_argument("--compatible", action="store_true", default=True, help="Mark as compatible")
    add_p.add_argument("--incompatible", action="store_false", dest="compatible", help="Mark as incompatible")
    add_p.add_argument("--ios-min", default="4.0", help="Minimum iOS version")
    add_p.add_argument("--ios-max", default="4.2.1", help="Maximum iOS version")
    add_p.add_argument("--notes", default="", help="Compatibility notes")
    add_p.add_argument("--category", default="Uncategorized", help="Category")
    add_p.add_argument("--author", default="Unknown", help="Author")
    add_p.add_argument("--source", default="Unknown", help="Source repository")

    # remove
    remove_p = sub.add_parser("remove", help="Remove user-added tweak entry")
    remove_p.add_argument("identifier", help="Tweak identifier")

    # scan
    sub.add_parser("scan", help="Scan installed packages for tweaks")

    # export
    export_p = sub.add_parser("export", help="Export database to file")
    export_p.add_argument("output", help="Output file path")

    # stats
    sub.add_parser("stats", help="Show database statistics")

    # categories
    sub.add_parser("categories", help="List all categories")

    # sources
    sub.add_parser("sources", help="List all sources")

    args = ap.parse_args()

    db = CompatDatabase(verbose=args.verbose)

    if args.cmd == "get":
        info = db.get(args.identifier)
        if info:
            result = info.copy()
            result["identifier"] = args.identifier
            print(json.dumps(result, indent=2))
        else:
            print(f"Tweak '{args.identifier}' not found in database")
            sys.exit(1)

    elif args.cmd == "search":
        compatible = None
        if args.compatible:
            compatible = True
        elif args.incompatible:
            compatible = False

        results = db.search(
            query=args.query,
            category=args.category,
            compatible=compatible,
            author=args.author,
            source=args.source
        )

        if not results:
            print("No matching tweaks found")
            return

        for r in results:
            status = "✓" if r["compatible"] else "✗"
            print(f"  {status} {r['identifier']:40s}  {r['name']:25s}  v{r['version']:10s}  [{r['category']}]  {r['notes'][:60]}")

    elif args.cmd == "add":
        if db.add(args.identifier, args.name, args.version, args.compatible,
                  args.ios_min, args.ios_max, args.notes, args.category, args.author, args.source):
            print(f"Added/updated {args.identifier}")
        else:
            sys.exit(1)

    elif args.cmd == "remove":
        if db.remove(args.identifier):
            print(f"Removed {args.identifier}")
        else:
            print(f"Tweak '{args.identifier}' not found or is built-in")
            sys.exit(1)

    elif args.cmd == "scan":
        db.update_from_installed()

    elif args.cmd == "export":
        if not db.export(args.output):
            sys.exit(1)

    elif args.cmd == "stats":
        stats = db.stats()
        print(json.dumps(stats, indent=2))

    elif args.cmd == "categories":
        for cat in db.get_categories():
            print(cat)

    elif args.cmd == "sources":
        for src in db.get_sources():
            print(src)


if __name__ == "__main__":
    main()