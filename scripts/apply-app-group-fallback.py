#!/usr/bin/env python3
"""Fallback overlay: make incoming-file delivery work without an App Group.

The signed App Group container only exists when the OS has registered
group.app.operit.incoming for a properly provisioned build. Unsigned / TrollStore
installs have no such container, so IncomingFileStore.root() throws and the app
shows "The Operit2 incoming-file App Group is unavailable".

This overlay keeps the App Group path first and falls back to the app's own
Application Support directory, so document-open deliveries and the in-app
attachment picker keep working. Cross-process share-extension handoff still
requires a real App Group, which is documented in the build notes.
"""
from __future__ import annotations

import sys
from pathlib import Path

ORIGINAL = '''  /// Locates the explicitly configured container shared by the app and extension.
  static func root() throws -> URL {
    guard let group = Bundle.main.object(forInfoDictionaryKey: "OperitIncomingAppGroup") as? String,
          let container = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group) else {
      throw InboxError.unavailable
    }
    let root = container.appendingPathComponent("IncomingAttachments", isDirectory: true)
    try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
    return root
  }
'''

REPLACEMENT = '''  /// Locates the shared container, falling back to a private inbox when the
  /// App Group was not provisioned (for example unsigned or TrollStore installs).
  static func root() throws -> URL {
    let group = Bundle.main.object(forInfoDictionaryKey: "OperitIncomingAppGroup") as? String
    if let group = group,
       let container = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group) {
      let root = container.appendingPathComponent("IncomingAttachments", isDirectory: true)
      try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
      return root
    }
    let support = try FileManager.default.url(for: .applicationSupportDirectory,
                                              in: .userDomainMask,
                                              appropriateFor: nil,
                                              create: true)
    let root = support.appendingPathComponent("IncomingAttachments", isDirectory: true)
    try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
    return root
  }
'''


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply-app-group-fallback.py <repo-root>")
    path = Path(sys.argv[1]) / "apps/flutter/app/ios/Shared/IncomingFileStore.swift"
    source = path.read_text()
    if REPLACEMENT in source:
        print("fallback already applied")
        return 0
    if ORIGINAL not in source:
        raise SystemExit(f"expected root() implementation not found in {path}")
    path.write_text(source.replace(ORIGINAL, REPLACEMENT))
    print(f"applied App Group fallback to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
