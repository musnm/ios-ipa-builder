#!/usr/bin/env python3
"""Embed ONLY the App Group entitlement into Operit2 and its share extension.

Deliberately minimal: the previous attempt also injected platform-application,
dynamic-codesigning and get-task-allow, which made the OS refuse the bundle at
launch. TrollStore (and any permanent-sign install) only needs the App Group for
FileManager.containerURL(forSecurityApplicationGroupIdentifier:) to resolve.

Two modes:
  --mode adhoc    ldid -S with entitlements (works for TrollStore installs)
  --mode xcent    write entitlements only, leave signing to the installer
"""
from __future__ import annotations

import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

GROUPS = {
    "app.operit": ["group.app.operit.incoming"],
    "app.operit.ShareExtension": ["group.app.operit.incoming"],
}


def log(msg: str) -> None:
    print(f"[ent] {msg}", flush=True)


def find_ldid() -> str | None:
    for name in ("ldid", "ldid2"):
        found = shutil.which(name)
        if found:
            return found
    return None


def entitlements_for(bundle_id: str, team: str) -> dict:
    return {
        "application-identifier": f"{team}.{bundle_id}",
        "com.apple.developer.team-identifier": team,
        "com.apple.security.application-groups": GROUPS.get(bundle_id, []),
    }


def sign(ldid: str, binary: Path, entitlements: Path) -> None:
    log(f"ldid -S {binary}")
    proc = subprocess.run([ldid, f"-S{entitlements}", str(binary)],
                          capture_output=True, text=True)
    if proc.stderr.strip():
        log(f"  stderr: {proc.stderr.strip()[:800]}")
    if proc.returncode != 0:
        raise SystemExit(f"ldid failed on {binary} ({proc.returncode})")


def verify(ldid: str, binary: Path, group: str) -> None:
    proc = subprocess.run([ldid, "-e", str(binary)], capture_output=True, text=True)
    text = proc.stdout
    if group not in text:
        raise SystemExit(f"{group} missing from {binary}; dumped={text[:400]!r}")
    log(f"verified {binary.name}: {group}")


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("usage: sign-operit2-appgroup.py <Runner.app> [--mode adhoc|bare] [--team 8KLRN8Q2NA]")
    app = Path(sys.argv[1]).resolve()
    mode = "adhoc"
    team = "8KLRN8Q2NA"
    args = sys.argv[2:]
    for i, a in enumerate(args):
        if a == "--mode" and i + 1 < len(args):
            mode = args[i + 1]
        if a == "--team" and i + 1 < len(args):
            team = args[i + 1]

    if not app.is_dir():
        raise SystemExit(f"not a bundle: {app}")

    work = app.parent / "_appgroup"
    work.mkdir(parents=True, exist_ok=True)

    main_info = plistlib.loads((app / "Info.plist").read_bytes())
    main_id = main_info.get("CFBundleIdentifier", "app.operit")
    runner = app / main_info.get("CFBundleExecutable", "Runner")
    extension = app / "PlugIns" / "ShareExtension.appex" / "ShareExtension"

    targets = [(runner, main_id)]
    if extension.is_file():
        targets.append((extension, f"{main_id}.ShareExtension"))
    else:
        log(f"warning: no extension at {extension}")

    ldid = find_ldid()
    log(f"mode={mode} ldid={ldid} team={team}")

    for binary, bundle_id in targets:
        ent_path = work / f"{bundle_id}.entitlements"
        ent_path.write_bytes(plistlib.dumps(entitlements_for(bundle_id, team), fmt=plistlib.FMT_XML))
        log(f"entitlements for {bundle_id}: {ent_path}")
        if mode == "adhoc":
            if not ldid:
                raise SystemExit("ldid required for adhoc mode")
            sign(ldid, binary, ent_path)
            verify(ldid, binary, "group.app.operit.incoming")
        else:
            log("bare mode: entitlements written, signing left to installer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
