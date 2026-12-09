#!/usr/bin/env python3
"""Embed TrollStore-compatible entitlements and ad-hoc sign an unsigned Operit2 build.

Must run on macOS where `ldid` is available (brew install ldid).
Signs the main executable and the share extension with the same App Group so
that FileManager.containerURL(forSecurityApplicationGroupIdentifier:) resolves
once TrollStore installs the bundle with permanent-signed permissions.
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
    "com.apple.private.cs.debugger": True,
    "dynamic-codesigning": True,
}


def run(cmd: list[str], **kwargs) -> None:
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kwargs)


def sign(binary: Path, entitlements: Path) -> None:
    if not binary.is_file():
        raise SystemExit(f"missing binary: {binary}")
    run(["ldid", f"-S{entitlements}", str(binary)])


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: sign-operit2-trollstore.py <Runner.app>")
    if shutil.which("ldid") is None:
        raise SystemExit("ldid is required (brew install ldid)")
    app = Path(sys.argv[1]).resolve()
    if not app.is_dir():
        raise SystemExit(f"not an app bundle: {app}")

    work = app.parent / "_entitlements"
    work.mkdir(parents=True, exist_ok=True)
    ent = work / "trollstore.entitlements"
    ent.write_bytes(plistlib.dumps(ENTITLEMENTS, fmt=plistlib.FMT_XML))

    # Main executable.
    executable = plistlib.loads((app / "Info.plist").read_bytes())["CFBundleExecutable"]
    sign(app / executable, ent)

    # Every nested bundle (share extension, frameworks with code signatures).
    signed = []
    for info in sorted(app.rglob("Info.plist")):
        bundle = info.parent
        if bundle == app:
            continue
        data = plistlib.loads(info.read_bytes())
        name = data.get("CFBundleExecutable")
        if not name:
            continue
        binary = bundle / name
        if not binary.is_file():
            continue
        sign(binary, ent)
        signed.append(str(binary.relative_to(app)))

    # Nested Swift/runtime dylibs inside frameworks.
    for dylib in sorted(app.rglob("*.dylib")):
        sign(dylib, ent)
        signed.append(str(dylib.relative_to(app)))

    # Verify the App Group actually landed in the Mach-O header.
    probe = subprocess.run(
        ["strings", "-a", str(app / executable)],
        capture_output=True, text=True, check=True,
    ).stdout
    if APP_GROUP not in probe:
        raise SystemExit(f"entitlement {APP_GROUP} not embedded in {executable}")
    if "com.apple.security.application-groups" not in probe:
        raise SystemExit("application-groups entitlement missing after signing")

    print(f"signed {len(signed) + 1} binaries; app group embedded: {APP_GROUP}")
    for item in signed:
        print("  ", item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
