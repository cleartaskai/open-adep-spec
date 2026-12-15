# WI-6 Annex A: Failure Codes

| Field | Value |
|---|---|
| Document | ADEP-WI6-WIRE Annex A, v0 draft.1 |
| Status | Draft for review. Not normative until v0.3.0 is tagged |
| Date | 2026-12-15 (draft.2: vectors cross-checked against all 40 M2 vectors) |
| Parent | `wire-format-v0-draft.md` §5.8 (S-8 verification result), WI-1 MC-11 |

## A.1 Rules

1. Every finding in a verification result (S-8 `findings`) carries one code from this annex and a human-readable `message` (WI-1 MC-11).
2. A code names what was detected. The property result says what it means. One defect can raise more than one code; a verifier reports every code it detects, not only the first.
3. Codes have the form `ADEP-<GRP>-<nnn>`. They are never reused or renumbered. A withdrawn code keeps its row.
4. A test vector's `expected.json` lists the codes a conforming verifier must report. A verifier may report more codes than listed, provided the property results match.
5. **Informative.** Verification Spec v0.2 procedure checks (V01 to V23) may cite these codes. The codes do not replace the property results (REC-022).

## A.2 Codes

### Structure (P-1)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-STR-001 | A JSON object has a duplicate member name | P-1 `FAIL`; evaluation stops | TV-CAN-01 |
| ADEP-STR-002 | `package.json` does not validate against the S-5 schema | P-1 `FAIL` | TV-STR-01 to TV-STR-03 |
| ADEP-STR-003 | A hashed or signed value cannot be canonicalized under RFC 8785 (for example, an integer outside ±2^53 or a lone surrogate) | P-1 `FAIL`; evaluation stops | TV-CAN-02 |
| ADEP-STR-004 | The container breaks WI-6 §7: missing required entry, repeated or unsafe entry name, or unsupported compression | P-1 `FAIL` | (to add) |
| ADEP-STR-005 | Unsupported `packageVersion` or `coreVersion` | P-1 `NOT_EVALUATED` for 0.1 and 0.2 (legacy, WI-6 §6); otherwise P-1 `FAIL` | (to add) |

### References (P-1, P-2)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-REF-001 | An event lists an `evidenceId` that is not in the manifest | P-1 `FAIL` | TV-REF-01 |
| ADEP-REF-002 | A captured manifest element is listed by no event, or by more than one | P-1 `FAIL` | TV-REF-02 |
| ADEP-REF-003 | A signature names a key or target that the package does not contain | P-2 `FAIL` | TV-REF-03 |
| ADEP-REF-004 | An `artifactReference` or artifact `path` names a file that is not in the container | P-1 `FAIL` | (to add) |

### Integrity (P-1)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-INT-001 | An element commitment or an event commitment root does not match its recomputed value | P-1 `FAIL` | TV-INT-01, TV-PRV-05 |
| ADEP-INT-002 | A hash link does not match: `prevEventHash`, or a signature's `target.hash` against the recomputed event hash | P-1 `FAIL` | TV-INT-02, TV-INT-03 |
| ADEP-INT-003 | `seq` is not 0, 1, 2 … in order: a gap or a repeat | P-1 `FAIL` | TV-OMI-01 |
| ADEP-INT-004 | Events in one chain carry different `chainId` values | P-1 `FAIL` | TV-INT-03 |
| ADEP-INT-005 | `integrity.packageHash` does not match the recomputed package hash | P-1 `FAIL` | (to add) |
| ADEP-INT-006 | File bytes do not match `contentHash` | P-1 `FAIL` | (to add) |
| ADEP-INT-007 | Two elements in the package share a salt | P-1 `FAIL` | TV-PRV-01 |

### Authenticity (P-2)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-AUT-001 | A signature does not verify over its signing input | P-2 `FAIL` | TV-INT-02, TV-SIG-03 |
| ADEP-AUT-002 | The signature algorithm is not `ES256`, is absent, or is `none` | P-2 `FAIL` | TV-SIG-03 |
| ADEP-AUT-003 | A signature the event or package requires is missing (M2: evidence-record and continuity counter-signature on each event) | P-2 `FAIL` | TV-SIG-01 |
| ADEP-AUT-004 | The key's registration does not permit this signature type | P-2 `FAIL` | (to add) |

### Trust (P-3)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-TRS-001 | The signing key is not one of the stated trust anchors | P-3 `FAIL`; P-2 unaffected | TV-TRS-01 |
| ADEP-TRS-002 | The signature falls outside the key's validity or after its revocation | P-3 `FAIL` | TV-SIG-02 (M3) |

### Provenance (P-4)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-PRV-001 | A policy or model reference hash does not match the supplied artifact | P-4 `MISMATCH` | TV-POL-01, TV-POL-02 |
| ADEP-PRV-002 | An event has an empty `sourceType` or `recordedBy` | P-4 `UNRESOLVED` | TV-REC-03 |
| ADEP-PRV-003 | A referenced policy or model artifact is not supplied | P-4 `UNRESOLVED` | (to add) |
| ADEP-PRV-004 | A policy was registered in the log after the decision that cites it | P-4 `MISMATCH` | TV-POL-03 (M3) |

### Completeness (P-5)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-CMP-001 | An expected class is in a gap state (`expected_not_captured`, `unavailable`, `arrived_late`) or has no element | P-5 `INCOMPLETE` | TV-OMI-02, TV-REC-02, TV-CMP-01, TV-CMP-02 |
| ADEP-CMP-002 | The chain has no `chain.seal` event, or the package has no seal | P-5 `INCOMPLETE` | TV-OMI-02 |
| ADEP-CMP-003 | A `redacted` element is reported as `expected_not_captured` | C-CMP-2 fails | TV-DSC-04 |

### Ordering and time (findings; P-6 at M3)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-ORD-001 | Two classes violate a WI-5 §4.2 ordering pair | Finding; P-6 `NOT_EVALUATED` at M2 | TV-ORD-01, TV-ORD-02 |
| ADEP-ORD-002 | A timestamp has no named time source | Finding; P-6 `NOT_EVALUATED` at M2 | TV-ORD-03 |
| ADEP-TMP-001 | Anchoring time later than `claimedTime` plus Δ | P-6 time `LATE` | TV-TMP-01 (M3) |
| ADEP-TMP-002 | `notBeforeCheckpoint` later than the anchoring checkpoint | P-6 time `INCONSISTENT` | TV-TMP-02 (M3) |
| ADEP-TMP-003 | No inclusion proof | P-6 time `UNANCHORED` | TV-TMP-03 (M3) |
| ADEP-LOG-001 | Checkpoint inconsistent with a witness-cosigned checkpoint | P-6 log `INCONSISTENT` | TV-LOG-01 (M3) |
| ADEP-LOG-002 | Checkpoint lacks an independent cosignature | P-6 log `UNWITNESSED` | TV-LOG-02 (M3) |

### Disclosure (informative until C-DSC-1 and C-DSC-2 exist)

| Code | Detected | Property effect | Vectors |
|---|---|---|---|
| ADEP-DSC-001 | A profile-mandatory element is redacted | Disclosure `NONCONFORMING` | TV-PRV-03 |
| ADEP-DSC-002 | An element is disclosed beyond the profile | Disclosure `EXCESS` | TV-PRV-04 |

"(to add)" marks codes that no published vector exercises yet. Seven remain: ADEP-STR-004, ADEP-STR-005, ADEP-REF-004, ADEP-INT-005, ADEP-INT-006, ADEP-AUT-004 and ADEP-PRV-003. None is required by an M2 minimum. Each needs a vector before v0.3.0, or a catalog note saying why not.
