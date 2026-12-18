# Open ADEP v0.3.0 — Release Notes

**Status:** content released December 17, 2026. The `v0.3.0` tag carries this content but incomplete release packaging; use `v0.3.1`, which has the same specification and schemas and is correctly packaged (see `RELEASE-NOTES-v0.3.1.md`).
**Previous release:** `v0.2.0-phase0` (November 25, 2026).

## In one paragraph

v0.2 defined what an Open ADEP evidence package must prove about an AI-assisted decision: integrity, authenticity, trust, provenance, completeness and timing. v0.3 defines the bytes. It adds a wire format, eleven JSON Schemas, 47 conformance test vectors for prior authorization, a common set of failure codes, and rules that keep the reference verifier independent of every system that produces evidence. Two implementations that pass the v0.3 suite can now produce and verify each other's packages.

## What's new

### Wire format (WI-6, new)

- Evidence Package Schema 0.3, evolved from the unpublished Schema 0.2 so field names keep a single home (REC-012).
- Encodings: RFC 8785 canonical JSON; hashes as `sha256:` plus lowercase hex; ES256 signatures as raw r‖s in base64url; RFC 3339 UTC times, each paired with a named time source.
- Salted, domain-separated element commitments with 32-byte salts; a commitment root per event; event chains linked by `prevEventHash`.
- Five typed signatures, each signing the canonical form of its own statement; a package seal over the package hash.
- The `.adep.zip` container: `package.json`, `evidence/`, `integrity/`, `disclosure/`.
- Section 8 examples copied from the test vectors, with real hashes and signatures.

### Schemas (new)

S-1 event header, S-2 evidence element, S-3 commitments (in `common`), S-4 signature, S-5 package, S-6 package seal, S-7 key registration, S-8 verification result, S-9 disclosure profile, S-10 tool manifest, S-11 import record. The four v0.2 schemas remain; `scope-declaration` now enforces RFC 3339 UTC times.

### Test vectors (new)

- 47 M2 vectors: valid approval, urgent and denial packages, and defects covering structure, references, integrity, signatures, trust, provenance, completeness, ordering, selective disclosure and export.
- Every failure code that can occur at M2 has at least one vector.
- A catalog of all 64 vectors, including the 12 M3 vectors that wait for transparency-log formats.
- Deterministic generation from published inputs; byte-identical on every run.
- Published test keys, for the suite only.

### Failure codes (WI-6 Annex A, new)

38 codes in nine groups: structure, references, integrity, authenticity, trust, provenance, completeness, ordering and time, and informative disclosure codes. Every finding in a verification result carries one.

### Specification changes

- **WI-1 Annex B §B.5:** the clean-room reference verifier must be independent of every producing implementation and shared producer library, not DecisionTrace only. New §B.5.1 (normative rules VI-1, VI-3, VI-6, VI-7, VI-8) and §B.5.2 (project policy VI-2, VI-4, VI-5). The project's verifier is written in Rust.
- **WI-1:** vector definitions now live in `vectors/CATALOG.md` (REC-003); catalog follow-ons on C-INT-2, C-TRS-2, C-AUT-3 and C-PRV-1 are done.
- **WI-2 OI-6** (time encoding) closed for encoding. **WI-4 OI-2** (salt length) closed. **WI-5 OI-7** (emergency-exception flag) closed: it is the required package field `emergencyException`.

## Compatibility

- v0.3 packages have `packageVersion` `0.3`. Verifiers may read 0.1 and 0.2 packages, label them `LEGACY_SUPPORTED`, and must not report them as conforming to v0.3 (WI-6 §6).
- Changes from Schema 0.2: one package signature became five typed signatures; chain fields moved from the package to each event; unsalted content hashes became salted commitments; free-text redaction status became the seven states; producer-written verification results moved out of the package.

## Decisions recorded in this release

Construction decisions WD-01 to WD-12 (WD-04 and WD-05 amended by N-2; WD-08, WD-09 and WD-11 refined by R-1 to R-3); N-1 to N-5; the five open items of the v0.3 work item §5.2; verifier-independence decisions VD-1 to VD-4; verifier-language decisions LD-1 to LD-4.

## Known limitations

- M3 is not covered: no transparency-log, checkpoint or receipt formats, so P-6 is `NOT_EVALUATED` throughout.
- The disclosure vectors use test profiles (TEST-INT, TEST-APL, TEST-META). The REG, APL, INT and TRV profiles still need counsel review.
- An expected class in state `disposed` has no completeness verdict yet (WI-2 OI-7); TV-PRV-06 does not assert one.
- Disclosure claims C-DSC-1 and C-DSC-2 remain open; their vectors are informative.

## Review

Lining Gao reviewed v0.3.0-rc.1 independently and reported no major issues (December 17, 2026). The remaining draft positions in WI-6 §9 and CATALOG §7 were confirmed the same day, and the right to relicense the Schema 0.2 text under Apache-2.0 (decision N-3) was confirmed.

## Credits

Vector author: Gang Zhang. Independent review: Lining Gao.

## Release integrity

See `RELEASE-NOTES-v0.3.1.md`. The `v0.3.1` manifest lists every released file and is anchored with OpenTimestamps.

## Release checklist (completed)

1. ~~Independent review of the vectors, WI-6, Annex A, the schemas and WI-1 §B.5; findings resolved.~~ Done December 17: no major issues.
2. ~~Remaining draft positions in WI-6 §9 and CATALOG §7 confirmed.~~ Done December 17.
3. ~~Relicensing of Schema 0.2 and Verification Spec v0.2 text to Apache-2.0 confirmed (N-3).~~ Done December 17.
4. ~~Pull request merged into `main`.~~ Done December 17, 2026.
5. ~~`RELEASE_MANIFEST.json` regenerated with the vectors and tools, timestamped with OpenTimestamps, `.zenodo.json` updated, and the release tagged.~~ Done December 17, 2026 as `v0.3.1`.
