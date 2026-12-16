# Open ADEP Test Vector Catalog

| Field | Value |
|---|---|
| Status | v0.3.0 release candidate. Normative when v0.3.0 is tagged, after independent review |
| Draft date | 2026-12-14; vectors generated 2026-12-15; seven vectors added 2026-12-16 |
| Source | Threat Model v0.1.2 §10 (34 vectors, unpublished) plus 30 vectors added in v0.3 (23 for the M2 minimums, 7 for the remaining Annex A failure codes) |
| Vector author | Gang Zhang |
| Independent review | Lining Gao |
| Licence | Apache-2.0, as the rest of this repository |

## 1. What this catalog is

This catalog is the single home for test-vector definitions (reconciliation register REC-003). Each row gives a vector's ID, what it is built from, and its expected result. The claims in WI-1 cite these IDs and do not define a second expected result.

The expected results here use the WI-1 property results, not the v0.1 dimension names in the threat model. The "v0.1 result" column keeps the original wording so the change can be traced. That alignment is the catalog follow-on that WI-1 names on C-INT-2, C-AUT-3 and C-PRV-2.

| v0.1 dimension | WI-1 property | Results |
|---|---|---|
| INTEGRITY | P-1 Integrity | `PASS`, `FAIL`, `NOT_EVALUATED` |
| AUTHENTICITY (signature binds) | P-2 Authenticity | `PASS`, `FAIL`, `NOT_EVALUATED` |
| AUTHENTICITY (key trusted, not revoked) | P-3 Trust | `PASS`, `FAIL`, `NOT_EVALUATED` |
| PROVENANCE | P-4 Provenance | `RESOLVED`, `UNRESOLVED`, `MISMATCH`, `NOT_EVALUATED` |
| COMPLETENESS | P-5 Completeness | `COMPLETE`, `INCOMPLETE`, `NOT_EVALUATED` |
| TEMPORAL, LOG | P-6 Temporal (time aspect and log aspect) | Time: `ANCHORED`, `LATE`, `UNANCHORED`, `INCONSISTENT`. Log: `WITNESSED`, `UNWITNESSED`, `INCONSISTENT`. Each aspect also `NOT_EVALUATED` |
| DISCLOSURE | No property yet (WI-1 OI-7: C-DSC-1, C-DSC-2 open) | `CONFORMING`, `NONCONFORMING`, `EXCESS` |

A vector's expected result lists only the properties it tests. Every property it does not list must still be reported, and must not be `FAIL`, `MISMATCH`, `INCOMPLETE` or `INCONSISTENT` unless the row says so.

## 2. Status values

| Status | Meaning |
|---|---|
| M2 | Required for M2 conformance. Published with expected results in v0.3.0 |
| M3 | Needs a transparency log, witness or external receipt. Defined now; expected results become normative at M3 |
| Informative | Published so implementers can try it. Not a conformance requirement until the claim it tests exists |
| Deferred | Construction depends on an open item; kept so the ID is not reused |
| Guidance | Not a package vector. Moved to implementer guidance |

IDs are never reused or renumbered. A withdrawn vector keeps its row with status `Withdrawn` and a reason.

## 3. Vectors from Threat Model v0.1.2 §10

| Vector | Construction | v0.1 result | Expected result (WI-1) | Claim | Status |
|---|---|---|---|---|---|
| TV-VALID-01 | Complete, sealed, anchored and witnessed package | All dimensions pass | P-1 to P-5 pass; P-6 `ANCHORED` and `WITNESSED` | All | M3 |
| TV-INT-01 | Flip one byte in a committed element | INTEGRITY `FAIL` | P-1 `FAIL` | C-INT-1 | M2 |
| TV-INT-02 | Modify an event and re-sign with the deployer key only | AUTHENTICITY `FAIL` | P-1 `FAIL` (C-INT-2); P-2 `FAIL` for the signature not replaced (C-AUT-2) | C-INT-2, C-AUT-2 | M2 |
| TV-INT-03 | Copy a valid event from another chain | INTEGRITY `FAIL` | P-1 `FAIL` | C-INT-1 | M2 |
| TV-SIG-01 | Remove the continuity counter-signature (the threat model's "witness countersignature") | AUTHENTICITY `FAIL` | P-2 `FAIL` for the missing binding | C-AUT-2 | M2 |
| TV-SIG-02 | Event signed after a logged key revocation | AUTHENTICITY `FAIL` | P-3 `FAIL` | C-AUT-3 | M3 |
| TV-SIG-03 | Unknown or `none` algorithm identifier | AUTHENTICITY `FAIL` | P-2 `FAIL` | C-AUT-1 | M2 |
| TV-TMP-01 | Anchoring time later than `claimedTime` plus Δ | TEMPORAL `LATE` | P-6 time `LATE` | C-TMP-1 | M3 |
| TV-TMP-02 | `notBeforeCheckpoint` later than the anchoring checkpoint | TEMPORAL `INCONSISTENT` | P-6 time `INCONSISTENT` | C-TMP-1 | M3 |
| TV-TMP-03 | No inclusion proof | TEMPORAL `UNANCHORED` | P-6 time `UNANCHORED` | C-TMP-1 | M3 |
| TV-OMI-01 | Remove a mid-chain event | INTEGRITY `FAIL` | P-1 `FAIL` (broken `prevEventHash` and `seq` gap); P-5 `INCOMPLETE` too, because the removed event held the only PA-EC-07 element | C-INT-1 | M2 |
| TV-OMI-02 | Remove tail events; no seal | COMPLETENESS `INCOMPLETE` | P-5 `INCOMPLETE` | C-CMP-1 | M2 |
| TV-OMI-03 | Sealed package; the log holds a leaf with a higher `seq` for the same chain | INTEGRITY `FAIL` | P-1 `FAIL` | C-LOG-1 | M3 |
| TV-FRK-01 | Two genesis leaves for the same `chainId` | INTEGRITY `FAIL` | P-1 `FAIL` | C-LOG-1 | M3 |
| TV-FRK-02 | Chain identity or genesis differs from an external receipt | INTEGRITY `FAIL` (receipt mismatch) | P-1 `FAIL`, failure code for receipt mismatch | C-LOG-1 | M3 |
| TV-POL-01 | Policy reference hash does not match the supplied policy | PROVENANCE `MISMATCH` | P-4 `MISMATCH` | C-PRV-2 | M2 |
| TV-POL-02 | Model reference hash does not match the supplied model | PROVENANCE `MISMATCH` | P-4 `MISMATCH` | C-PRV-2 | M2 |
| TV-POL-03 | Policy's log registration is later than the decision event that cites it | PROVENANCE `MISMATCH` (registered after use) | P-4 `MISMATCH`, failure code for registered after use | C-PRV-2 | M3 |
| TV-LOG-01 | Checkpoint inconsistent with a witness-cosigned checkpoint | LOG `INCONSISTENT` | P-6 log `INCONSISTENT` | C-LOG-1 | M3 |
| TV-LOG-02 | Checkpoint lacks an independent cosignature | LOG `UNWITNESSED` | P-6 log `UNWITNESSED` | C-LOG-1 | M3 |
| TV-CAN-01 | Duplicate JSON keys | Reject (parse failure) | Package rejected before evaluation; P-1 `FAIL` | C-INT-1 | M2 |
| TV-CAN-02 | Committed bytes that RFC 8785 cannot produce: an element value holds an integer outside ±2^53, and the producer committed to its own serialization | Reject | P-1 `FAIL`, ADEP-STR-003 | C-INT-1 | M2 |
| TV-CAN-03 | The same string in NFC and in NFD | Distinct hashes; both verifiers match published hashes | Two inputs; each hash equals the published expected hash; the hashes differ (no Unicode normalization, WI-4 SEC-CRYPTO-6) | C-INT-1 | M2 |
| TV-REC-01 | AI rationale event | Labelled "as recorded by component" | P-4 `RESOLVED`; reconstruction labels the content as recorded by the named component | C-PRV-1 | M2 |
| TV-REC-02 | A redacted element and an absent profile-required event | Both labelled `GAP` | P-5 `INCOMPLETE`; the absent class is a gap; the redacted element stays `redacted`; nothing inferred fills either | C-CMP-2 | M2 |
| TV-PRV-01 | Two elements share a salt | Nonconforming (flagged) | P-1 `FAIL`, failure code for duplicate salt (WD-08, WI-4 A-7) | C-INT-1 | M2 |
| TV-PRV-02 | A log leaf contains a field not on the allow list | Nonconforming | Nonconforming log leaf (WI-4 PRV boundary rules) | none yet | M3 |
| TV-PRV-03 | A profile-mandatory element is redacted | DISCLOSURE `NONCONFORMING` | Disclosure `NONCONFORMING` | C-DSC-1 (open) | Informative |
| TV-PRV-04 | An element is disclosed beyond the profile | DISCLOSURE `EXCESS` | Disclosure `EXCESS` | C-DSC-2 (open) | Informative |
| TV-PRV-05 | Redacted element with an altered commitment | INTEGRITY `FAIL` | P-1 `FAIL` | C-INT-1 | M2 |
| TV-PRV-06 | Crypto-shredded package | INTEGRITY `PASS`; elements `UNAVAILABLE` | P-1 `PASS`; affected elements in state `disposed` (decision N-5). P-5 and the verdict are not asserted (WI-2 OI-7) | C-INT-1, C-CMP-2 | M2 |
| TV-PRV-07 | A sensitive (D5) element redacted | Type tag is `sensitive`; real type not recoverable | Clear-text type tag is `sensitive`; no field reveals the real type | none yet | Informative |
| TV-PRV-08 | Amendment appended to an element | Original and amendment both verifiable | Not defined until the amendment procedure is settled (WI-2 OI-5) | none yet | Deferred |
| TV-PRV-09 | Full synthetic run with log capture | No element value or salt in application logs | Not a package vector: a CI log scan on a synthetic run | none | Guidance |

## 4. Vectors added in v0.3

These cover the M2 minimums in WI-1 Annex A where the threat model has no vector.

| Vector | Construction | Expected result (WI-1) | Minimum | Status |
|---|---|---|---|---|
| TV-PKG-01 | Normal-flow prior-authorization package, approved | All claims pass; completeness verdict `complete` | MC-1, MC-4, MC-5, MC-6, MC-9 | M2 |
| TV-PKG-02 | Urgent-flow package | All claims pass; verdict `complete` | MC-1 | M2 |
| TV-PKG-03 | Denial-flow package | All claims pass; verdict `complete` | MC-1 | M2 |
| TV-STR-01 | A required field is missing | P-1 `FAIL`, structural failure code | MC-2 | M2 |
| TV-STR-02 | A field has the wrong type | P-1 `FAIL`, structural failure code | MC-2 | M2 |
| TV-STR-03 | Malformed structure (for example, the manifest is not an object) | P-1 `FAIL`, structural failure code | MC-2 | M2 |
| TV-REF-01 | An event cites an element not in the manifest | P-1 `FAIL`, referential failure code | MC-3 | M2 |
| TV-REF-02 | The manifest lists an element that is not in the package | P-1 `FAIL`, referential failure code | MC-3 | M2 |
| TV-REF-03 | A signature references an unknown object | P-2 `FAIL`, referential failure code | MC-3 | M2 |
| TV-TRS-01 | Valid signature by a key outside the stated trust anchors | P-2 `PASS`; P-3 `FAIL` | MC-5 | M2 |
| TV-CMP-01 | Incomplete, and the gap is documented | P-5 `INCOMPLETE`; verdict `incomplete-documented` | MC-6 | M2 |
| TV-CMP-02 | Incomplete, and the gap is not documented | P-5 `INCOMPLETE`; verdict `incomplete-undocumented` | MC-6 | M2 |
| TV-CMP-03 | A class the scope marks excluded | Class recorded as `excluded`; P-5 not `INCOMPLETE` on that ground alone | MC-6 | M2 |
| TV-ORD-01 | PA-EC-06 timestamped earlier than PA-EC-04 | Ordering finding for that pair; both P-6 aspects `NOT_EVALUATED` | MC-7 | M2 |
| TV-ORD-02 | PA-EC-11 timestamped earlier than PA-EC-09 | Ordering finding for that pair; both P-6 aspects `NOT_EVALUATED` | MC-7 | M2 |
| TV-ORD-03 | A timestamp with no named time source | Finding for missing time source (WI-4 SEC-TEMP-1); both P-6 aspects `NOT_EVALUATED` | MC-7 | M2 |
| TV-DSC-01 | Full disclosure | All claims pass | MC-8 | M2 |
| TV-DSC-02 | Partial redaction | P-1 `PASS`; redacted elements `redacted`; commitments verify without content | MC-8, MC-9 | M2 |
| TV-DSC-03 | Full redaction (metadata only) | P-1 `PASS`; every element `redacted` | MC-8 | M2 |
| TV-DSC-04 | The producer's report lists a redacted element as `expected_not_captured` | ADEP-CMP-003; the verifier's own P-5, from the manifest, is `COMPLETE` | MC-8 | M2 |
| TV-EXP-01 | Export, re-import and re-verify a complete package | Results identical before and after | MC-10 | M2 |
| TV-EXP-02 | Export, re-import and re-verify a redacted package | Results identical before and after | MC-10 | M2 |
| TV-REC-03 | An event with a blank source type | P-4 `UNRESOLVED` | C-PRV-1 gap | M2 |

### 4.1 Vectors for the remaining failure codes

Added December 16 so that every Annex A code that can occur at M2 has a vector.

| Vector | Construction | Expected result (WI-1) | Code | Status |
|---|---|---|---|---|
| TV-STR-04 | The container holds an entry named `../outside.txt` | P-1 `FAIL`; the entry is never extracted | ADEP-STR-004 | M2 |
| TV-STR-05 | `packageVersion` is `"0.9"` | P-1 `FAIL` (not a legacy version) | ADEP-STR-005 | M2 |
| TV-REF-04 | A present element's `artifactReference` names a file the container does not hold | P-1 `FAIL` | ADEP-REF-004 | M2 |
| TV-INT-04 | The issuer is edited after sealing; package hash and seal left unchanged | P-1 `FAIL` | ADEP-INT-005 | M2 |
| TV-INT-05 | One bit of the clinical-note file is flipped; its name and `contentHash` are unchanged | P-1 `FAIL` | ADEP-INT-006 | M2 |
| TV-SIG-04 | An evidence record is signed with the witness key, whose registration permits only continuity counter-signatures | P-2 `FAIL` | ADEP-AUT-004 | M2 |
| TV-POL-04 | PA-EC-03 cites a policy artifact the package does not supply | P-4 `UNRESOLVED` | ADEP-PRV-003 | M2 |

MC-11 (failure reporting) has no vectors of its own. Every failure vector's `expected.json` carries a machine-readable failure code, and the verifier must also give a human-readable explanation. The failure-code list is defined with S-8 (verification result).

## 5. Totals

| Group | Count |
|---|---|
| Threat model vectors | 34 |
| Added in v0.3 | 30 (23 for the M2 minimums, 7 for the remaining failure codes) |
| Published | 64 |
| M2 | 47 (17 from the threat model including TV-PRV-06, plus 30 added) |
| M3 | 12 |
| Informative | 3 |
| Deferred | 1 |
| Guidance | 1 |

## 6. Layout of each vector

```
vectors/<ID>/
  input/            package or inputs, exactly as a verifier receives them
  expected.json     expected property results, states and failure codes
  README.md         construction, what it tests, claim and minimum
```

Keys used to sign vectors are in `vectors/keys/`. They are test keys only and must never be trusted outside the suite. Vectors are generated without adep-core and checked by `tools/check-vectors`. Once v0.3.0 is tagged, every vector's hash is fixed in `vectors/MANIFEST.json`; changing a vector after that needs a new version and a change-control entry labelled `spec-defect`, `impl-defect` or `vector-defect` (threat model §13).

## 7. Open points for review

1. TV-PRV-06 state: settled as `disposed` (decision N-5, December 14).
2. TV-PRV-01 as P-1 `FAIL` versus a separate nonconformance flag. This draft treats a duplicate salt as an integrity failure because A-7 makes unique salts a precondition of the commitment's hiding property; the reviewer may prefer a warning.
3. TV-CAN-01 reports P-1 `FAIL`, which assumes the verifier still emits a result for an unparseable package. WI-1 does not say whether a parse failure yields a result object or only an error.
4. Field names in this catalog (`claimedTime`, `notBeforeCheckpoint`, `prevEventHash`, `chainId`) follow WD-01 camelCase. They change if decision N-1 keeps Schema 0.2 names.

## 8. Generated so far

`tools/generate-vectors/generate.py` (deterministic, independent of adep-core) has generated all 47 M2 vectors: the 17 M2 vectors from the threat model and the 30 added in v0.3. `tools/check-vectors/check_vectors.py` checks their layout and schemas.

Notes on construction:

- **TV-CAN-02** is refined from the threat model's wording. A verifier canonicalizes before it verifies, so "a signature over non-canonical bytes" only fails P-2. The structural case that C-INT-1 names is a value the producer could not canonicalize at all, which is what this vector carries.
- **TV-DSC-01 to TV-DSC-04, TV-EXP-02 and TV-PRV-05** use test disclosure profiles (TEST-INT, TEST-APL, TEST-META), carried as `disclosure/profile.json`. They are not the REG, APL, INT and TRV profiles, whose class lists still need counsel review.
- **TV-ORD-01 to TV-ORD-03** expect findings (ADEP-ORD-001, ADEP-ORD-002) with every property unchanged; both P-6 aspects stay `NOT_EVALUATED` at M2.
- **TV-EXP-01 and TV-EXP-02** each have two inputs that must give identical results and the same recomputed package hash.
- **TV-PRV-06** asserts P-1 to P-3 and the `disposed` state only; see the TV-PRV-06 row.

The 12 M3 vectors wait for the log formats, which v0.3 does not define.
