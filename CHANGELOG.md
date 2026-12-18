# Changelog

All notable changes to the Open ADEP specification, schemas, test vectors and tools. Versions follow semantic versioning. Changes that alter bytes, result tokens, failure codes or a public interface are always listed.

## [0.3.1] — 2026-12-17

Packaging and reproducibility fix. Specification and schemas are identical to 0.3.0.

### Fixed
- Status text switched from "release candidate" to "released".
- The vector generator writes UTF-8 with LF line endings on every platform, so regenerating on Windows reproduces the committed bytes.
- The vector generator compresses with its own deterministic DEFLATE encoder instead of the platform's zlib, whose output differs between builds. The `reimported.adep.zip` containers of TV-EXP-01 and TV-EXP-02 were re-encoded as a result; they decode to exactly the same entries, and their expected results are unchanged.
- `RELEASE_MANIFEST.json` regenerated for this release, now covering the test vectors and tools; anchored with OpenTimestamps. The v0.2.0-phase0 manifest and receipt are archived in `releases/v0.2.0-phase0/`.
- Removed files committed by mistake on the 0.3.0 tag (eight `.patch` files, a pip output file, a renamed receipt).

## [0.3.0] — 2026-12-17

Tagged with incomplete release packaging; use 0.3.1.

Independent review by Lining Gao completed with no major issues (2026-12-17).

See [RELEASE-NOTES-v0.3.0.md](RELEASE-NOTES-v0.3.0.md) for the full notes.

### Added
- WI-6 Wire Format (Evidence Package Schema 0.3) and WI-6 Annex A failure codes (38 codes).
- Schemas S-1 to S-11: `common`, `event-header`, `evidence-element`, `signature`, `evidence-package` (0.3), `package-seal`, `key-registration`, `verification-result`, `disclosure-profile`, `tool-manifest`, `import-record`.
- 47 M2 test vectors, `vectors/CATALOG.md` (64 vectors catalogued), published test keys.
- `tools/generate-vectors` (deterministic generator) and `tools/check-vectors` (layout and schema check).
- WI-1 Annex B §B.5.1 (verifier-independence rules) and §B.5.2 (project policy).
- `CHANGELOG.md` and `RELEASE-NOTES-v0.3.0.md`.

### Changed
- WI-1 Annex B §B.5: clean-room verifier independence extended from DecisionTrace to every producing implementation and shared producer library.
- WI-1: vector catalog location moved to `vectors/CATALOG.md`; catalog follow-ons on C-INT-2, C-TRS-2, C-AUT-3, C-PRV-1 marked done.
- `scope-declaration.schema.json`: `collectionStartTime` and `collectionEndTime` must be RFC 3339 UTC with `Z` (closes the encoding half of WI-2 OI-6). **Changes accepted bytes.**
- WI-4 OI-2 closed: salts are 32 bytes, unique within a package.
- WI-5 OI-7 closed: the emergency-exception flag is the required package field `emergencyException`.
- README updated for v0.3.
- WI-2 §3 terminology note: "element ID" is the wire-format field `evidenceId`.
- WI-6 §9 and CATALOG §7 points resolved; N-3 relicensing rights confirmed.


## [0.2.0-phase0] — 2026-11-25

### Added
- Phase 0 specifications WI-1 to WI-5 and four JSON Schema fragments (scope declaration, evidence-element state, completeness report, expected evidence classes).
- `RELEASE_MANIFEST.json` with OpenTimestamps receipt; Zenodo metadata.
