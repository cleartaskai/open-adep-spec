# Open ADEP v0.3.1 — Release Notes

**Released:** December 17, 2026. **Supersedes:** `v0.3.0` (same day).

## Summary

v0.3.1 is a packaging and reproducibility fix. Its specification and schemas are **identical** to v0.3.0, the independently reviewed release described in [RELEASE-NOTES-v0.3.0.md](RELEASE-NOTES-v0.3.0.md). Every test vector gives the same expected results; two test containers were re-encoded (see below). Use v0.3.1, and pin it, in any implementation.

## Why there is a v0.3.1

The `v0.3.0` tag was created before the release-preparation script had run. As a result, v0.3.0:

- still says "release candidate" in its status text;
- carries the old v0.2.0-phase0 `RELEASE_MANIFEST.json` (12 files) instead of a manifest for v0.3;
- carries an OpenTimestamps receipt that re-stamps that old manifest;
- contains files committed by mistake (eight `.patch` files and a pip output file named `4.18`).

None of this affects the normative content. Published tags are never moved, so the fix is a new release.

## What changed from v0.3.0

| Change | Detail |
| --- | --- |
| Status text | WI-6, Annex A, the vector catalog, README, release notes and changelog say "released" |
| Release manifest | Regenerated for v0.3.1. Covers every released file (specifications, schemas, test vectors, tools), hashed from the bytes git stores. Anchored with OpenTimestamps |
| Archived receipt | The v0.2.0-phase0 manifest and its Bitcoin-anchored receipt are kept in `releases/v0.2.0-phase0/` |
| Stray files | Removed; `*.patch` added to `.gitignore` |
| Release tooling | `tools/release/prepare_release.py` gains a `--verify` gate that must pass before pushing or tagging, and refuses to run with untracked or unexpected files present (files ignored by `.gitignore` are allowed) |
| Vector generator | Writes its text files as UTF-8 with LF line endings on every platform. On Windows, v0.3.0's generator wrote CRLF and the local code page, so regenerating there did not reproduce the committed bytes. It also compresses with its own deterministic DEFLATE encoder: v0.3.0 used the platform's zlib, whose compressed output differs between builds |
| Test vectors | `vectors/TV-EXP-01/input/reimported.adep.zip` and `vectors/TV-EXP-02/input/reimported.adep.zip`, the only DEFLATE-compressed containers, were re-encoded by the new encoder. They decode to exactly the same entries: names, order, dates, CRCs, sizes and contents. Expected results and package hashes are unchanged. Every other vector file is byte-identical to v0.3.0 |
| Zenodo metadata | Version 0.3.1 |

## Verifying the release

1. `RELEASE_MANIFEST.json` lists the SHA-256 digest and size of every released file and the commit it was taken from (`source_commit`).
2. `ots verify RELEASE_MANIFEST.json.ots` confirms when the manifest existed, once the Bitcoin attestation is complete (a few hours after release).
3. Running `python tools/check-vectors/check_vectors.py .` and regenerating the vectors reproduces the suite byte for byte.
