# Operit2 iOS V8 investigation

Source pinned to AAswordman/Operit2@f350c2314e04a58ee299bb00bb7af068260fe7fa.

## Evidence

Original run: https://github.com/musnm/ios-ipa-builder/actions/runs/47998350539
Original macOS job: 147247834474. Downloaded its completed job log through a short GitHub Actions report job because the API connector truncates large responses.

- 06:13:57 UTC: V8 preparation started.
- 06:14:10 UTC: cargo build --release --target aarch64-apple-ios --jobs 6.
- 06:14:36 UTC: Compiling v8 v152.2.0.
- 06:14:38 UTC: last visible normal Cargo output (temporal_capi).
- 07:30 UTC: cancellation cleanup. No compiler failure shown before cancellation.

The original nonverbose log cannot prove what happened during the silent interval.

Diagnostic run: https://github.com/musnm/ios-ipa-builder/actions/runs/48011523664
Artifact: operit2-v8-diagnostics (16145214823).
The diagnostic sampled about ten minutes and was deliberately cancelled to collect its always-uploaded logs, rather than waiting eighty minutes for timeout.

- v8.log: 7,403,340 characters; process log: 291,487 characters.
- Ninja progress advanced to 1177 / 3884.
- No FAILED: or error: lines found in the sampled verbose log.
- Clang processes remained active; .ninja_log showed completed objects at successive samples.
- At the end of sampling, Ninja was compiling macOS ARM64 Torque-generated initializer objects needed by the source-build host tools.
- About 39 GiB disk space remained at the last sample.

Conclusion: the diagnostic run was actively compiling, not deadlocked. Normal Cargo hides build-script output, causing apparent inactivity. This does not establish that the entire original 75-minute silent interval was healthy, nor does it prove eventual success of the full build.

## Builder-only changes

Commit fab00496b369763540b964a1c2cc683287fa4403:

- Enable cargo -vv through a narrowly asserted local edit after computing the original V8 cache key.
- Keep upstream V8 feature flags, source patch, Cargo job count and toolchain versions unchanged.
- Capture V8 and Flutter output plus minute-by-minute process/disk/Ninja samples.
- Bound V8 step to 180 minutes and Flutter step to 120 minutes; job ceiling 350 minutes.
- Restore V8 cache and explicitly save verified engine artifacts immediately after preparation succeeds, so later Flutter failure does not lose a completed engine.
- Upload diagnostics even if a later build step fails.
- Skip duplicate proxy generation and duplicate zip packaging; preserve upstream framework validation and validate the final Payload IPA before publication.

Existing upstream checks validate engine configuration and artifact SHA-256 before reuse. The Xcode Rust bridge calls the same preparation function and reuses that validated engine. Upstream cache maintenance does not prune tools/release/work/ios-v8.

The eleven multiline shell scripts in the changed workflow passed bash -n. GitHub accepted and dispatched the workflow. End-to-end IPA validation is pending; successful dispatch is not a successful IPA build.

Full run: https://github.com/musnm/ios-ipa-builder/actions/runs/48014717878
Rootfs succeeded. macOS V8 step began 2026-12-08 08:07:58 UTC.
