#!/usr/bin/env python3
"""Apply a reproducible iOS 16.0 source compatibility overlay to Operit2."""
from pathlib import Path
import json
import plistlib

root = Path.cwd()
ios = root / 'apps/flutter/app/ios'
changes = []

def replace(path, old, new):
    source = path.read_text()
    if old not in source:
        raise RuntimeError(f'Expected source pattern not found: {path}: {old!r}')
    path.write_text(source.replace(old, new))
    changes.append(str(path.relative_to(root)))

replace(ios / 'Runner.xcodeproj/project.pbxproj',
        'IPHONEOS_DEPLOYMENT_TARGET = 16.4;',
        'IPHONEOS_DEPLOYMENT_TARGET = 16.0;')
replace(ios / 'Podfile', "'16.4'", "'16.0'")
replace(ios / 'build_arm64_runtime.sh',
        '${IPHONEOS_DEPLOYMENT_TARGET:-16.4}',
        '${IPHONEOS_DEPLOYMENT_TARGET:-16.0}')
info_path = ios / 'Flutter/AppFrameworkInfo.plist'
info = plistlib.loads(info_path.read_bytes())
assert info['MinimumOSVersion'] == '16.4'
info['MinimumOSVersion'] = '16.0'
info_path.write_bytes(plistlib.dumps(info, sort_keys=False))
changes.append(str(info_path.relative_to(root)))

# Keep fatal diagnostic + abort behavior for prebuilt C++ dependencies that
# reference the newer libc++ entry absent from the device's iOS 16.1.2.
# c_api.cpp is necessarily linked into Runner, avoiding archive dead stripping.
api = root / 'hosts/ios/linux-runtime/src/api/c_api.cpp'
source = api.read_text()
assert 'operit_ios16_libcpp_compat' not in source
source += '''

#if defined(__APPLE__)
// operit_ios16_libcpp_compat: preserve fatal diagnostic + abort semantics.
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
namespace std { inline namespace __1 {
__attribute__((visibility("default"), noreturn))
void __libcpp_verbose_abort(const char* format, ...) {
    va_list args;
    va_start(args, format);
    vfprintf(stderr, format, args);
    va_end(args);
    abort();
}
} }
#endif
'''
api.write_text(source)
changes.append(str(api.relative_to(root)))
for path in (ios / 'Podfile', ios / 'Runner.xcodeproj/project.pbxproj',
             ios / 'build_arm64_runtime.sh', ios / 'Flutter/AppFrameworkInfo.plist'):
    assert '16.4' not in path.read_text(), path
out = root / 'diagnostics'
out.mkdir(exist_ok=True)
(out / 'ios16-overlay.json').write_text(json.dumps({
    'deployment_target': '16.0', 'device_os': '16.1.2',
    'fixed_missing_symbol': '__ZNSt3__122__libcpp_verbose_abortEPKcz',
    'modified_files': changes,
}, indent=2) + '\n')
print('Applied iOS 16.0 source overlay:', *changes, sep='\n  ')
