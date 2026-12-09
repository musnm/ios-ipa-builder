#!/usr/bin/env python3
"""Embed TrollStore entitlements and ad-hoc sign an unsigned Operit2 build.

Runs on macOS. Requires ldid; the workflow step installs it before calling here.
Signs the main executable and every nested bundle with the same App Group so that
FileManager.containerURL(forSecurityApplicationGroupIdentifier:) resolves once
TrollStore installs the bundle with permanent-signed permissions.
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


def log(msg: str) -> None:
    print(f"[sign] {msg}", flush=True)


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    log("+ " + " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stdout.strip():
        log("  out: " + proc.stdout.strip()[:2000])
    if proc.stderr.strip():
        log("  err: " + proc.stderr.strip()[:2000])
    if check and proc.returncode != 0:
        raise SystemExit(f"command failed ({proc.returncode}): {' '.join(cmd)}")
    return proc


def find_ldid() -> str:
    for name in ("ldid", "ldid2", "ldid_macosx_arm64"):
        found = shutil.which(name)
        if found:
            log(f"using {name}: {found}")
            return found
    raise SystemExit(
        "ldid not found on PATH. Looked for: ldid, ldid2, ldid_macosx_arm64. "
        "PATH=" + sys.prefix + ":" + str(Path.home() / "bin")
    )


def dump_entitlements(ldid: str, binary: Path) -> str:
    proc = run([ldid, "-e", str(binary)], check=False)
    if proc.returncode != 0:
        return ""
    return proc.stdout


def sign(ldid: str, binary: Path, entitlements: Path) -> bool:
    if not binary.is_file():
        log(f"skip missing binary: {binary}")
        return False
    proc = run([ldid, f"-S{entitlements}", str(binary)], check=False)
    if proc.returncode != 0:
        raise SystemExit(f"ldid failed on {binary} (exit {proc.returncode})")
    return True


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: sign-operit2-trollstore.py <Runner.app>")
    app = Path(sys.argv[1]).resolve()
    if not app.is_dir():
        raise SystemExit(f"not an app bundle: {app}")

    ldid = find_ldid()

    work = app.parent / "_entitlements"
    work.mkdir(parents=True, exist_ok=True)
    ent = work / "trollstore.entitlements"
    ent.write_bytes(plistlib.dumps(ENTITLEMENTS, fmt=plistlib.FMT_XML))
    log(f"entitlements written: {ent}")

    main_info = plistlib.loads((app / "Info.plist").read_bytes())
    executable = main_info.get("CFBundleExecutable", "Runner")
    log(f"main executable: {executable}")

    signed: list[str] = []
    if sign(ldid, app / executable, ent):
        signed.append(executable)

    for info in sorted(app.rglob("Info.plist")):
        bundle = info.parent
        if bundle == app:
            continue
        try:
            data = plistlib.loads(info.read_bytes())
        except Exception as exc:  # noqa: BLE001
            log(f"skip unreadable plist {info}: {exc}")
            continue
        name = data.get("CFBundleExecutable")
        if not name:
            continue
        binary = bundle / name
        if not binary.is_file():
            log(f"executable declared but absent: {binary}")
            continue
        if sign(ldid, binary, ent):
            signed.append(str(binary.relative_to(app)))

    for dylib in sorted(app.rglob("*.dylib")):
        if sign(ldid, dylib, ent):
            signed.append(str(dylib.relative_to(app)))

    # Verify through ldid itself; strings on __TEXT,__entitlements is unreliable.
    ok = []
    for rel in [executable] + [s for s in signed if s != executable]:
        binary = app / rel
        dumped = dump_entitlements(ldid, binary)
        if APP_GROUP in dumped:
            ok.append(rel)

    log(f"signed binaries: {len(signed)}")
    for rel in signed:
        log("  " + rel)
    log(f"verified with App Group: {len(ok)}")

    if executable not in ok:
        raise SystemExit(f"{executable} does not expose {APP_GROUP} after signing")

    ext = app / "PlugIns" / "ShareExtension.appex" / "ShareExtension"
    if ext.is_file() and "ShareExtension.appex/ShareExtension" not in ok:
        raise SystemExit("ShareExtension does not expose the App Group after signing")

    log(f"OK: App Group {APP_GROUP} embedded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
