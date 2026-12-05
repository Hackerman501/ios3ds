#!/usr/bin/env python3
"""
Automatic Tweak Conflict Detector

Detects conflicts between installed Substrate tweaks by analyzing:
- Overlapping DynamicLibraries (same target executables/bundles)
- Conflicting MobileSubstrate filters
- File overwrites in dpkg
- Known incompatible combinations
"""

import argparse
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional

# Known incompatible tweak pairs (identifier1, identifier2, reason)
KNOWN_CONFLICTS = [
    ("com.modmyi.sbsettings", "com.exile90.opennotifier",
     "Both modify status bar; may cause duplicate icons or crashes"),
    ("com.macciti.WinterBoard", "com.ebd.cylinder",
     "Both hook SpringBoard page transitions; visual glitches possible"),
    ("com.rpetrich.activator", "com.guillermomontoya.barrel",
     "Both use gesture recognizers on SpringBoard; may interfere"),
    ("com.iphonehacks.3g-unrestrictor", "com.saurik.veency",
     "Both hook CoreTelephony/Network; potential conflicts"),
]

# Tweaks that hook the same critical system components
CRITICAL_HOOKS = {
    "SpringBoard": [
        "com.modmyi.sbsettings",
        "com.exile90.opennotifier",
        "com.macciti.WinterBoard",
        "com.ebd.cylinder",
        "com.guillermomontoya.barrel",
        "com.rpetrich.activator",
    ],
    "MobileSafari": [
        "com.skyglow.tlsfix",
    ],
    "CFNetwork": [
        "com.skyglow.tlsfix",
    ],
    "UIApplication": [
        "com.rpetrich.activator",
    ],
    "lockdownd": [],
}


class ConflictDetector:
    def __init__(self, verbose=False):
        self.verbose = verbose
        self.installed_tweaks = {}
        self.tweak_filters = {}
        self.tweak_files = {}

    def log(self, msg):
        if self.verbose:
            print(msg, flush=True)

    def _run_cmd(self, cmd, timeout=30):
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "timeout"
        except Exception as e:
            return -1, "", str(e)

    def scan_installed(self):
        """Scan all installed packages for Substrate tweaks."""
        self.log("Scanning installed packages for Substrate tweaks...")

        # Get all installed packages
        rc, out, err = self._run_cmd("dpkg -l 2>/dev/null | grep '^ii'")
        if rc != 0:
            self.log("Failed to get installed packages")
            return

        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                pkg_id = parts[1]
                pkg_ver = parts[2]

                # Check if it has DynamicLibraries
                rc2, out2, _ = self._run_cmd(f"dpkg -L {pkg_id} 2>/dev/null | grep -i 'DynamicLibraries'")
                if rc2 == 0 and out2.strip():
                    self.installed_tweaks[pkg_id] = {
                        "version": pkg_ver,
                        "dynamic_libs": []
                    }
                    self._analyze_tweak(pkg_id)

    def _analyze_tweak(self, pkg_id: str):
        """Analyze a single tweak's DynamicLibraries and filters."""
        # List all files in the package
        rc, out, _ = self._run_cmd(f"dpkg -L {pkg_id} 2>/dev/null")
        if rc != 0:
            return

        dynamic_libs = []
        for line in out.splitlines():
            line = line.strip()
            if "DynamicLibraries" in line and line.endswith(".dylib"):
                dynamic_libs.append(line)
            elif line.endswith(".plist") and "DynamicLibraries" in line:
                # Filter plist
                self._parse_filter_plist(pkg_id, line)

        self.installed_tweaks[pkg_id]["dynamic_libs"] = dynamic_libs

        # Also get package metadata
        rc, out, _ = self._run_cmd(f"dpkg -s {pkg_id} 2>/dev/null")
        if rc == 0:
            info = {}
            for line in out.splitlines():
                if ":" in line:
                    key, val = line.split(":", 1)
                    info[key.strip()] = val.strip()
            self.installed_tweaks[pkg_id]["info"] = info

    def _parse_filter_plist(self, pkg_id: str, plist_path: str):
        """Parse a MobileSubstrate filter plist."""
        # Read from the installed package location
        full_path = plist_path
        if not os.path.isabs(full_path):
            full_path = "/" + full_path

        if not os.path.exists(full_path):
            return

        try:
            with open(full_path, "rb") as f:
                plist = plistlib.load(f)

            filter_data = {
                "plist_path": plist_path,
                "filters": plist.get("Filter", {}),
            }

            # Extract bundle/executable filters
            filter_dict = plist.get("Filter", {})
            bundles = filter_dict.get("Bundles", [])
            executables = filter_dict.get("Executables", [])
            classes = filter_dict.get("Classes", [])

            filter_data["bundles"] = bundles
            filter_data["executables"] = executables
            filter_data["classes"] = classes

            self.tweak_filters[pkg_id] = filter_data
            self.log(f"Parsed filter for {pkg_id}: bundles={bundles}, executables={executables}")

        except Exception as e:
            self.log(f"Failed to parse filter plist {plist_path}: {e}")

    def detect_file_conflicts(self) -> List[Dict]:
        """Detect file overwrite conflicts using dpkg."""
        conflicts = []

        rc, out, _ = self._run_cmd("dpkg -l 2>/dev/null | grep '^ii'")
        if rc != 0:
            return conflicts

        # Get all files per package
        pkg_files = {}
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                pkg_id = parts[1]
                rc2, out2, _ = self._run_cmd(f"dpkg -L {pkg_id} 2>/dev/null")
                if rc2 == 0:
                    files = set()
                    for f in out2.splitlines():
                        f = f.strip()
                        if f and not f.endswith("/"):
                            files.add(f)
                    pkg_files[pkg_id] = files

        # Find overlaps
        pkgs = list(pkg_files.keys())
        for i in range(len(pkgs)):
            for j in range(i + 1, len(pkgs)):
                pkg1, pkg2 = pkgs[i], pkgs[j]
                overlap = pkg_files[pkg1] & pkg_files[pkg2]
                # Filter out expected overlaps (documentation, common dirs)
                real_overlap = {
                    f for f in overlap
                    if not f.startswith("/usr/share/doc/") and
                       not f.startswith("/usr/share/man/") and
                       not f.startswith("/var/lib/dpkg/") and
                       f not in ["/.", "/usr", "/usr/lib", "/Library", "/Library/MobileSubstrate"]
                }
                if real_overlap:
                    conflicts.append({
                        "type": "file_overwrite",
                        "packages": [pkg1, pkg2],
                        "files": sorted(real_overlap),
                        "severity": "high" if any(f.endswith(".dylib") or f.endswith(".plist") for f in real_overlap) else "medium"
                    })

        return conflicts

    def detect_filter_conflicts(self) -> List[Dict]:
        """Detect MobileSubstrate filter conflicts."""
        conflicts = []

        # Group tweaks by target
        target_map = {}  # target -> list of (pkg_id, filter_type)

        for pkg_id, filter_data in self.tweak_filters.items():
            for bundle in filter_data.get("bundles", []):
                target_map.setdefault(("bundle", bundle), []).append(pkg_id)
            for exe in filter_data.get("executables", []):
                target_map.setdefault(("executable", exe), []).append(pkg_id)
            for cls in filter_data.get("classes", []):
                target_map.setdefault(("class", cls), []).append(pkg_id)

        # Find conflicts (multiple tweaks targeting same thing)
        for target, pkgs in target_map.items():
            if len(pkgs) > 1:
                # Check if it's a known critical target
                target_type, target_name = target
                is_critical = False
                for critical_target, tweak_list in CRITICAL_HOOKS.items():
                    if target_type == "bundle" and target_name in tweak_list:
                        is_critical = True
                    if target_type == "executable" and target_name in tweak_list:
                        is_critical = True

                conflicts.append({
                    "type": "filter_overlap",
                    "target_type": target_type,
                    "target": target_name,
                    "packages": pkgs,
                    "severity": "high" if is_critical else "medium",
                    "description": f"Multiple tweaks hook {target_type} '{target_name}'"
                })

        return conflicts

    def detect_known_conflicts(self) -> List[Dict]:
        """Check for known incompatible tweak combinations."""
        conflicts = []
        installed = set(self.installed_tweaks.keys())

        for pkg1, pkg2, reason in KNOWN_CONFLICTS:
            if pkg1 in installed and pkg2 in installed:
                conflicts.append({
                    "type": "known_incompatible",
                    "packages": [pkg1, pkg2],
                    "reason": reason,
                    "severity": "high"
                })

        return conflicts

    def detect_dependency_conflicts(self) -> List[Dict]:
        """Detect version conflicts in dependencies."""
        conflicts = []

        # Get all dependencies
        pkg_deps = {}
        for pkg_id in self.installed_tweaks:
            rc, out, _ = self._run_cmd(f"dpkg -s {pkg_id} 2>/dev/null | grep -E '^(Depends|Pre-Depends):'")
            if rc == 0:
                deps = {}
                for line in out.splitlines():
                    if ":" in line:
                        _, val = line.split(":", 1)
                        # Parse dependencies (simplified)
                        for dep in val.split(","):
                            dep = dep.strip()
                            # Extract package name and version constraint
                            match = re.match(r"([\w\-\.+]+)\s*(?:\(([^)]+)\))?", dep)
                            if match:
                                name = match.group(1)
                                constraint = match.group(2) if match.group(2) else "any"
                                deps[name] = constraint
                pkg_deps[pkg_id] = deps

        # Check for conflicting version requirements
        # This is a simplified check - real implementation would parse version constraints
        dep_versions = {}
        for pkg_id, deps in pkg_deps.items():
            for dep, constraint in deps.items():
                if dep not in dep_versions:
                    dep_versions[dep] = []
                dep_versions[dep].append((pkg_id, constraint))

        for dep, requirements in dep_versions.items():
            if len(requirements) > 1:
                # Check if constraints are compatible (simplified)
                constraints = set(r[1] for r in requirements)
                if len(constraints) > 1 and "any" not in constraints:
                    conflicts.append({
                        "type": "dependency_conflict",
                        "package": dep,
                        "required_by": [r[0] for r in requirements],
                        "constraints": list(constraints),
                        "severity": "medium",
                        "description": f"Conflicting version requirements for {dep}"
                    })

        return conflicts

    def run_full_scan(self) -> Dict:
        """Run all conflict detection checks."""
        self.scan_installed()

        all_conflicts = []
        all_conflicts.extend(self.detect_file_conflicts())
        all_conflicts.extend(self.detect_filter_conflicts())
        all_conflicts.extend(self.detect_known_conflicts())
        all_conflicts.extend(self.detect_dependency_conflicts())

        # Sort by severity
        severity_order = {"high": 0, "medium": 1, "low": 2}
        all_conflicts.sort(key=lambda c: severity_order.get(c.get("severity", "low"), 3))

        return {
            "tweaks_scanned": len(self.installed_tweaks),
            "tweaks": list(self.installed_tweaks.keys()),
            "conflicts": all_conflicts,
            "conflict_count": len(all_conflicts),
            "high_severity": sum(1 for c in all_conflicts if c.get("severity") == "high"),
            "medium_severity": sum(1 for c in all_conflicts if c.get("severity") == "medium"),
            "low_severity": sum(1 for c in all_conflicts if c.get("severity") == "low"),
        }

    def generate_report(self, results: Dict, format: str = "text") -> str:
        """Generate a human-readable report."""
        if format == "json":
            return json.dumps(results, indent=2)

        lines = []
        lines.append("=" * 60)
        lines.append("Substrate Tweak Conflict Detection Report")
        lines.append("=" * 60)
        lines.append(f"Tweaks scanned: {results['tweaks_scanned']}")
        lines.append(f"Conflicts found: {results['conflict_count']}")
        lines.append(f"  High severity:   {results['high_severity']}")
        lines.append(f"  Medium severity: {results['medium_severity']}")
        lines.append(f"  Low severity:    {results['low_severity']}")
        lines.append("")

        if not results["conflicts"]:
            lines.append("No conflicts detected. All tweaks appear compatible.")
            return "\n".join(lines)

        for conflict in results["conflicts"]:
            severity = conflict.get("severity", "unknown").upper()
            lines.append(f"[{severity}] {conflict['type'].replace('_', ' ').title()}")

            if "packages" in conflict:
                lines.append(f"  Packages: {', '.join(conflict['packages'])}")
            if "target_type" in conflict:
                lines.append(f"  Target: {conflict['target_type']} '{conflict['target']}'")
            if "files" in conflict:
                lines.append(f"  Files: {', '.join(conflict['files'][:5])}")
                if len(conflict['files']) > 5:
                    lines.append(f"    ... and {len(conflict['files']) - 5} more")
            if "reason" in conflict:
                lines.append(f"  Reason: {conflict['reason']}")
            if "description" in conflict:
                lines.append(f"  Details: {conflict['description']}")
            if "constraints" in conflict:
                lines.append(f"  Constraints: {', '.join(conflict['constraints'])}")
            lines.append("")

        return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Automatic Tweak Conflict Detector")
    ap.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    ap.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    ap.add_argument("--output", "-o", help="Output file (default: stdout)")

    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("scan", help="Run full conflict scan")

    file_p = sub.add_parser("files", help="Check file conflicts only")
    filter_p = sub.add_parser("filters", help="Check filter conflicts only")
    known_p = sub.add_parser("known", help="Check known conflicts only")
    deps_p = sub.add_parser("deps", help="Check dependency conflicts only")

    args = ap.parse_args()

    detector = ConflictDetector(verbose=args.verbose)

    if args.cmd == "scan":
        results = detector.run_full_scan()
    elif args.cmd == "files":
        detector.scan_installed()
        results = {"conflicts": detector.detect_file_conflicts(), "conflict_count": 0}
    elif args.cmd == "filters":
        detector.scan_installed()
        results = {"conflicts": detector.detect_filter_conflicts(), "conflict_count": 0}
    elif args.cmd == "known":
        detector.scan_installed()
        results = {"conflicts": detector.detect_known_conflicts(), "conflict_count": 0}
    elif args.cmd == "deps":
        detector.scan_installed()
        results = {"conflicts": detector.detect_dependency_conflicts(), "conflict_count": 0}

    if args.cmd != "scan":
        results["conflict_count"] = len(results["conflicts"])
        results["high_severity"] = sum(1 for c in results["conflicts"] if c.get("severity") == "high")
        results["medium_severity"] = sum(1 for c in results["conflicts"] if c.get("severity") == "medium")
        results["low_severity"] = sum(1 for c in results["conflicts"] if c.get("severity") == "low")

    report = detector.generate_report(results, args.format)

    if args.output:
        with open(args.output, "w") as f:
            f.write(report)
        print(f"Report written to {args.output}")
    else:
        print(report)

    # Exit with error code if high-severity conflicts found
    if results.get("high_severity", 0) > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()