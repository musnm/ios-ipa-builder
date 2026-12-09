#!/usr/bin/env python3
"""Embed TrollStore entitlements into the Operit2 app and share extension.

Only the two binaries that must share an App Group are signed:
  Payload/Runner.app/Runner
  Payload/Runner.app/PlugIns/ShareExtension.appex/ShareExtension

Frameworks shipped by Flutter already carry Apple signatures and must not be
re-signed with ldid; doing so fails and previously aborted the whole step.
"""
from __future__ import annotations

import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

APP_GROUP = "group.app.operit.incoming"

ENTITLEMENTS = {
    "application-identifier": "app.operit",
    "com.apple.developer.team-identifier": "app.operit",
    "com.apple.security.application-groups": [APP_GROUP],
    "get-task-allow": True,
    "platform-application": True,
    "run-unsigned-code": True,
    "dynamic-codesigning": True,
}


def log(message: str) -> None:
    print(f"[sign] {message}", flush=True)


def find_ldid() -> str:
    for name in ("ldid", "ldid2", "ldid_macosx_arm64"):
        found = shutil.which(name)
        if found:
            log(f"ldid: {found}")
            return found
    raise SystemExit("ldid not found on PATH")


def sign(ldid: str, binary: Path, entitlements: Path) -> None:
    log(f"signing {binary}")
    proc = subprocess.run([ldid, f"-S{entitlements}", str(binary)],
                          capture_output=True, text=True)
    if proc.stdout.strip():
        log("  stdout: " + proc.stdout.strip()[:1500])
    if proc.stderr.strip():
        log("  stderr: " + proc.stderr.strip()[:1500])
    if proc.returncode != 0:
        raise SystemExit(f"ldid failed on {binary} with exit {proc.returncode}")


def read_entitlements(ldid: str, binary: Path) -> str:
    proc = subprocess.run([ldid, "-e", str(binary)], capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else ""


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: sign-operit2-trollstore.py <Runner.app>")
    app = Path(sys.argv[1]).resolve()
    if not app.is_dir():
        raise SystemExit(f"not a bundle: {app}")

    ldid = find_ldid()

    work = app.parent / "_entitlements"
    work.mkdir(parents=True, exist_ok=True)
    ent = work / "trollstore.entitlements"
    ent.write_bytes(plistlib.dumps(ENTITLEMENTS, fmt=plistlib.FMT_XML))
    log(f"entitlements: {ent}")

    main_info = plistlib.loads((app / "Info.plist").read_bytes())
    runner = app / main_info.get("CFBundleExecutable", "Runner")
    extension = app / "PlugIns" / "ShareExtension.appex" / "ShareExtension"

    targets = [runner]
    if extension.is_file():
        targets.append(extension)
    else:
        log(f"warning: extension binary absent at {extension}")

    for binary in targets:
        sign(ldid, binary, ent)

    ok = []
    for binary in targets:
        dumped = read_entitlements(ldid, binary)
        rel = binary.relative_to(app)
        if APP_GROUP in dumped:
            ok.append(str(rel))
            log(f"verified {rel}: {APP_GROUP} present")
        else:
            log(f"NOT verified {rel}; dumped={dumped[:400]!r}")

    if str(runner.relative_to(app)) not in ok:
        raise SystemExit(f"{APP_GROUP} missing from main executable after signing")
    if extension.is_file() and str(extension.relative_to(app)) not in ok:
        raise SystemExit(f"{APP_GROUP} missing from share extension after signing")

    log(f"OK: {len(ok)} binaries carry {APP_GROUP}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
