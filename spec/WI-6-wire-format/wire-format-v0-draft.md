# Open ADEP WI-6: Wire Format and Evidence Package Schema 0.3

| Field | Value |
|---|---|
| Document | ADEP-WI6-WIRE-v0.3.1 |
| Status | Normative. Released in Open ADEP v0.3.1 on 2026-12-17 (same normative content as v0.3.0) |
| Date | 2026-12-14 |
| Editor | Spec editor (Gang Zhang) |
| Reviewer | Lining Gao (review completed 2026-12-17, no major issues) |
| Replaces | Evidence Package Schema 0.2 (`Open-ADEP-Schema-0.1.md`, unpublished), per decision N-1 |
| Licence | Apache-2.0. Text carried over from Schema 0.2 is relicensed under decision N-3; the right to relicense was confirmed on 2026-12-17 |

### Revision history

| Version | Date | Change |
|---|---|---|
| v0-draft.1 | 2026-12-14 | First outline. Object model, encodings and field tables for S-1 to S-9; S-10 and S-11 stubbed |
| v0-draft.2 | 2026-12-14 | R-1, R-2 and R-3 approved by the independent reviewer; recorded in the decision table and §9 |
| v0-draft.3 | 2026-12-15 | `emergencyException` made required, closing WI-5 OI-7 |
| v0-draft.4 | 2026-12-15 | Schemas S-1 to S-8 published in `schemas/`; §5.8 aligned with WI-1 §7 verification context; Annex A failure codes added; §5.3 points to `common.schema.json` |
| v0-draft.5 | 2026-12-15 | S-9 to S-11 published; §5.10 field tables; `timeSource` absence made a finding (§5.1) |
| v0-draft.6 | 2026-12-16 | S-10 gains `independenceStatements` for WI-1 Annex B §B.5.2 |
| v0.3.0-rc.1 | 2026-12-16 | Release candidate: §8 examples from the vectors; status set for review before the v0.3.0 tag |
| v0.3.0-rc.2 | 2026-12-17 | Independent review completed with no major issues; §9 points 4 to 7 confirmed; N-3 rights confirmed |
| v0.3.1 | 2026-12-17 | Released. Normative content identical to rc.2 and to the v0.3.0 tag; v0.3.1 corrects release packaging only |

### Decisions this document applies

| ID | Decision | Where |
|---|---|---|
| N-1 | Evolve Evidence Package Schema 0.2 into 0.3; keep its names where they fit | §3, §5 |
| N-2 | Hashes as `sha256:` plus lowercase hex; hash algorithm `SHA-256`; base64url for signatures, salts and keys | §4.3 |
| N-3 | Schema 0.2 text relicensed to Apache-2.0 | Header |
| N-4 | Decision Bill of Materials (DBOM) deferred past v0.3 | §5.5 |
| N-5 | A crypto-shredded element is in state `disposed` | §5.2 |
| WD-01 to WD-12 | Construction decisions in the v0.3 work item §5, with WD-04 and WD-05 amended by N-2 | §4 |
| R-1, R-2, R-3 | Domain-separated commitment with 32-byte salts; domain-tagged commitment root; Architecture §38 container names. Approved by Lining Gao, 2026-12-14 | §4.6, §4.7, §7 |

Three refinements go beyond the original WD wording. They are marked **[R-1]**, **[R-2]** and **[R-3]** where they appear. Lining Gao approved all three on 2026-12-14; they replace the earlier wording of WD-08, WD-09 and WD-11.

---

## 1. Purpose and scope

**Informative.** WI-1 to WI-5 say what an evidence package must prove. They do not say what the bytes look like. Two implementations that follow WI-1 to WI-5 could still produce packages that cannot verify each other. This document fixes the bytes: the objects, their fields, how they are encoded, what each signature covers, and how a package is put in a file.

In scope: the event header, evidence element, commitment, signature, package, package seal, key registration, verification result and disclosure profile, plus the package container.

Out of scope for v0.3: the transparency log leaf and checkpoint formats (M3), the DBOM (N-4), amendment events beyond a reserved event type (WI-2 OI-5), and re-anchoring for algorithm change (threat model RR-5).

## 2. Conformance language

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are used as in RFC 2119 and RFC 8174 when they appear in capitals. Sections marked **Informative** contain no requirements.

## 3. Relation to Schema 0.2 and to WI-1 to WI-5

**Informative.** Reconciliation register REC-012 made Schema 0.2 the single home for evidence field names. This document is that home's next version. It keeps Schema 0.2's camelCase names, `profile`, `evidenceTier`, `disclosure`, `compatibility`, `extensions` and `artifacts` objects. It changes what WI-1 to WI-5 require it to change:

| Schema 0.2 | Schema 0.3 | Reason |
|---|---|---|
| One `signature` object per package | `signatures` array of typed signatures (§5.4) | WI-3 §5: five signature types |
| `integrity.previousRecordHash`, `integrity.sequenceNumber`, `integrity.ledgerId` | Moved to the event header as `prevEventHash`, `seq`, `chainId` (§5.1) | WI-4 SEC-INTEG-1: chains are per event |
| `evidenceItem.contentHash` (unsalted) | `evidenceItem.commitment` (salted, §4.6); `contentHash` kept for the bytes of a file | WI-4 A-7, privacy model PR-20 |
| `evidenceItem.redactionStatus` (free text) | `evidenceItem.state`, one of seven codes (§5.2) | WI-2 §3 |
| `verificationResult` inside the package | Removed. A verification result is its own object (§5.8) | A result written by the producer is not an independent verification (WI-1 §B.5) |
| `dbom` required | Optional and not evaluated in v0.3 | N-4 |
| `packageVersion` `0.1`, `0.2` | `0.3` | §6 |

Field names from WI-4 §4.1 map one to one: `chain_id` is `chainId`, `prev_event_hash` is `prevEventHash`, `claimed_time` is `claimedTime`, `not_before_checkpoint` is `notBeforeCheckpoint`, and `seq` is unchanged (WD-01).

## 4. Encodings

### 4.1 Canonical form

1. Every hashed or signed JSON value MUST be serialized with RFC 8785 (JSON Canonicalization Scheme) before hashing or signing (WI-4 SEC-CRYPTO-6).
2. A parser MUST reject a document with duplicate member names (TV-CAN-01).
3. Strings MUST NOT be Unicode-normalized. NFC and NFD forms of the same text are different values (TV-CAN-03).
4. Numbers in hashed or signed objects SHOULD be integers within ±2^53. Decimal values SHOULD be carried as strings, so that canonical number formatting cannot differ between implementations.

### 4.2 Time (WD-02, WD-03)

1. Every timestamp MUST be an RFC 3339 date-time in UTC with the `Z` suffix. A fraction of a second MAY be present.
2. Every evidence timestamp MUST be paired with a time source field whose value is `local`, `ntp` or `tsa` (WI-4 SEC-TEMP-1). A timestamp without one is reported as a finding (TV-ORD-03).
3. The literal `open` MAY appear only as the end of a collection window (WI-2 §2.2.4).

### 4.3 Hashes, binary values and algorithm identifiers (WD-04, WD-05 as amended by N-2)

| Value | Encoding | Example |
|---|---|---|
| Hash | `sha256:` followed by 64 lowercase hex digits | `sha256:9f86d0…0a08` |
| Hash algorithm identifier | `SHA-256` | |
| Signature algorithm identifier | `ES256` | |
| Signature value | base64url without padding, 86 characters (64 raw bytes) | |
| Salt | base64url without padding, 43 characters (32 bytes) | |
| Public key | JWK object with `kty` `EC`, `crv` `P-256`, `x`, `y` (base64url) | |

Verifiers MUST accept only `SHA-256` and `ES256` in v0.3. Any other value, an absent value or `none` MUST fail (WI-4 SEC-CRYPTO-4; TV-SIG-03). Verifiers MUST reject uppercase hex in hashes, so that each hash has one spelling.

**Informative.** Schema 0.2 allowed uppercase hex. Lowercase only is a tightening; a 0.2 package is read under §6.

### 4.4 Signature bytes (WD-06)

An ES256 signature value MUST be the 64-byte concatenation of r and s, each 32 bytes big-endian, as in JWS (RFC 7518 §3.4). DER-encoded signatures MUST be rejected.

### 4.5 Identifiers (WD-10)

1. `chainId` MUST be 16 or more random bytes from a cryptographic random source, encoded base64url, and MUST NOT be derived from any member, claim or authorization identifier (privacy model PR-25; WI-4 PRV-ID-1).
2. `packageId`, `eventId`, `evidenceId` and `signatureId` MUST be UUID version 4 strings in lowercase.

### 4.6 Element commitment (WD-08) **[R-1]**

For each evidence element:

```
salt        = 32 bytes from a cryptographic random source, unique within the package
committed   = RFC 8785 bytes of {"evidenceType": <real type>, "value": <value>}        for JSON values
            = RFC 8785 bytes of {"evidenceType": <real type>, "contentHash": <hash>}   for file content
commitment  = "sha256:" + hex( SHA-256( "OpenADEP-v0/element" || 0x00 || "SHA-256" || 0x00 || salt || committed ) )
```

1. Salts MUST be 32 bytes. This meets the 128-bit floor of WI-4 A-7 and the 256-bit rule of privacy model PR-20.
2. A salt MUST NOT be reused within a package. A verifier that finds two equal salts MUST report P-1 `FAIL` (TV-PRV-01).
3. The salt MUST be present when the element's value is disclosed, and MUST be absent when the element is `redacted` (WD-08; T-19).
4. For a sensitive (D5) element, the clear `evidenceType` MUST be `sensitive`; the real type appears only inside `committed` (privacy model PR-23).

### 4.7 Commitment root (WD-09) **[R-2]**

```
root = "sha256:" + hex( SHA-256( "OpenADEP-v0/root" || 0x00 || RFC 8785 bytes of [c_1, c_2, …, c_n] ) )
```

where `c_1` to `c_n` are the commitment strings of the event's elements, ordered by `evidenceId` in ascending byte order. An event with no elements has the root of the empty array. A Merkle tree is not required (WI-4 §4.2).

### 4.8 Event hash and chain

```
eventHash = "sha256:" + hex( SHA-256( RFC 8785 bytes of the event header ) )
```

The event header (§5.1) contains no signature fields, so the whole header is hashed. The first event of a chain has `seq` 0 and `prevEventHash` `null`. Every later event MUST have `seq` one greater than the previous event and `prevEventHash` equal to the previous event's `eventHash` (TV-OMI-01, TV-INT-03).

### 4.9 What a signature signs (WD-07)

A signature object (§5.4) is a statement. Its signing input is the RFC 8785 bytes of the signature object with the `value` member removed. The statement names its target by hash, so the signature covers the target, the signature type, the key and the algorithm together (WI-4 SEC-INTEG-1).

### 4.10 Package hash and seal input (WD-12)

```
packageHash = "sha256:" + hex( SHA-256( RFC 8785 bytes of package.json with "seal" removed
                                         and "integrity.packageHash" removed ) )
```

The package seal signature (§5.6) targets `packageHash`. It therefore covers every declared record and relationship in `package.json`, and nothing about completeness (WI-3 §5.2).

## 5. Objects

Each object below has a JSON Schema file in `schemas/` (draft 2020-12, `$id` under `urn:open-adep:wi6:`). S-1 to S-11 are published: `common`, `event-header`, `evidence-element`, `signature`, `package-seal`, `key-registration`, `evidence-package`, `verification-result`, `disclosure-profile`, `tool-manifest` and `import-record`. Schemas check structure only; hashes, signatures and references are checked by verifiers. Field tables give the name, type, whether it is required, and its source.

### 5.1 Event header (S-1, `event-header.schema.json`)

| Field | Type | Req. | Notes | Source |
|---|---|---|---|---|
| `eventId` | UUID v4 | Yes | | WD-10 |
| `chainId` | base64url | Yes | | WI-4 §4.1, PR-25 |
| `seq` | integer ≥ 0 | Yes | | WI-4 §4.1 |
| `prevEventHash` | hash or `null` | Yes | `null` only when `seq` is 0 | WI-4 §4.1 |
| `eventType` | string | Yes | A WI-5 event type, `record.amendment` (reserved) or `chain.seal` | WI-5, threat model T-30 |
| `sourceType` | string | Yes | Kind of source that recorded the event; blank is P-4 `UNRESOLVED` (TV-REC-03) | WI-1 C-PRV-1 |
| `recordedBy` | string | Yes | Actor or component that recorded the event | WI-1 C-PRV-1 |
| `claimedTime` | RFC 3339 | Yes | Advisory; not a temporal result | WI-4 §4.1, threat model §2.2 |
| `timeSource` | `local`, `ntp`, `tsa` | Yes | Absence is finding ADEP-ORD-002 (TV-ORD-03), not a schema error, so it stays reportable | WI-4 SEC-TEMP-1 |
| `notBeforeCheckpoint` | hash | M3 | Hash of the latest log checkpoint seen | WI-4 §4.1 |
| `evidenceIds` | array of UUID | Yes | Elements committed by this event, ascending | MC-3 |
| `commitmentRoot` | hash | Yes | §4.7 | WI-4 SEC-INTEG-2 |
| `hashAlgorithm` | `SHA-256` | Yes | | N-2 |

`chain.seal` fixes the chain length. It is a chain operation, not the package seal signature (WI-3 §5.3).

### 5.2 Evidence element (S-2, `evidence-element.schema.json`; Schema 0.2 `evidenceItem`)

| Field | Type | Req. | Notes | Source |
|---|---|---|---|---|
| `evidenceId` | UUID v4 | Yes | Schema 0.2 name kept; WI text calls it the element ID | Schema 0.2 |
| `evidenceClass` | string | Yes | Expected-evidence class, for example `PA-EC-04` | WI-5 |
| `evidenceType` | string | Yes | Clear type tag; `sensitive` for D5 | Schema 0.2, PR-23 |
| `state` | enum | Yes | `present`, `redacted`, `excluded`, `expected_not_captured`, `unavailable`, `arrived_late`, `disposed` | WI-2 §3 (existing schema) |
| `commitment` | hash | When captured | §4.6 | WD-08 |
| `salt` | base64url | When disclosed | Absent when `redacted` | WD-08 |
| `value` | JSON | When disclosed inline | | |
| `contentHash` | hash | For file content | Hash of the file bytes in `evidence/` | Schema 0.2 |
| `mediaType` | string | For file content | | Schema 0.2 |
| `artifactReference` | string | For file content | Path inside the container | Schema 0.2 |
| `materialToDecision` | boolean | Yes | | Schema 0.2 |
| `role` | string | No | | Schema 0.2 |
| `sourceReference`, `fhirReference` | string | No | | Schema 0.2 |
| `retrievedAt` | RFC 3339 | No | With `retrievedAtSource` | Schema 0.2, WD-03 |
| `retrievedAtSource` | `local`, `ntp`, `tsa` | With `retrievedAt` | | WD-03 |

State rules:

1. `redacted`: `commitment` present; `salt`, `value` and file bytes absent. The commitment still verifies under the event root (TV-DSC-02).
2. `disposed`: removed under a documented retention policy, including crypto-shredding. `commitment` stays; content and salt are gone; P-1 is unaffected (N-5; TV-PRV-06).
3. `expected_not_captured` and `unavailable`: no `commitment`. Each is a gap for P-5.
4. A `redacted` element MUST NOT be reported as `expected_not_captured` (TV-DSC-04).

### 5.3 Commitment (S-3)

**Informative.** v0.3 does not need a separate commitment object: the commitment is a field of the element (§5.2) and the root is a field of the header (§5.1). S-3 is kept as `$defs` entries (`commitment`, `commitmentRoot`) in `schemas/common.schema.json`, shared by S-1 and S-2, so the hash pattern is defined once.

### 5.4 Signature (S-4, `signature.schema.json`; replaces Schema 0.2 `signature`)

| Field | Type | Req. | Notes |
|---|---|---|---|
| `signatureId` | UUID v4 | Yes | |
| `signatureType` | enum | Yes | `evidence-record`, `institutional-co-signature`, `continuity-counter-signature`, `package-seal`, `log-receipt` (WI-3 §5.1: these five and no others) |
| `target` | object | Yes | `{"kind": "event" \| "package", "id": <UUID>, "hash": <eventHash or packageHash>}` |
| `keyId` | string | Yes | Refers to a key registration (§5.7) |
| `algorithm` | `ES256` | Yes | |
| `signedAt` | RFC 3339 | No | Advisory, with `signedAtSource` |
| `signedAtSource` | `local`, `ntp`, `tsa` | With `signedAt` | |
| `value` | base64url | Yes | §4.4; excluded from the signing input (§4.9) |

Rules:

1. An `evidence-record` or `institutional-co-signature` targets an event. A `continuity-counter-signature` targets an event and MUST NOT be applied to an event whose `seq` and `prevEventHash` do not extend the chain. A `package-seal` targets the package.
2. A `log-receipt` carries an inclusion proof and checkpoint instead of an ES256 value. Its format is M3 and is not defined in v0.3; the type is reserved.
3. A signature whose `keyId` matches no key registration fails as a referential error (TV-REF-03).

### 5.5 Package (S-5, `evidence-package.schema.json`, version 0.3)

| Field | Type | Req. | Notes | Source |
|---|---|---|---|---|
| `packageVersion` | `0.3` | Yes | | §6 |
| `packageId` | UUID v4 | Yes | | Schema 0.2, WD-10 |
| `createdAt` | RFC 3339 | Yes | With `createdAtSource` | Schema 0.2 |
| `issuer` | string | Yes | | Schema 0.2 |
| `profile` | object | Yes | `profileId` (for example `ADEP-PA`), `coreVersion` `0.3`, `sectorProfile` | Schema 0.2 |
| `evidenceTier` | enum | Yes | `operational`, `audit-grade`, `litigation-grade` | Schema 0.2 |
| `decision` | object | Yes | Unchanged from Schema 0.2 | Schema 0.2 |
| `scopeDeclaration` | object | Yes | Existing schema | WI-2 |
| `events` | array of S-1 | Yes | Ordered by `chainId`, then `seq` | |
| `evidenceManifest` | array of S-2 | Yes | | Schema 0.2 name kept |
| `artifacts` | array | No | File entries in `evidence/`, as Schema 0.2 | Schema 0.2 |
| `signatures` | array of S-4 | Yes | | WI-3 §5 |
| `keyRegistrations` | array of S-7 | Yes | Keys used by `signatures` | WI-3 |
| `emergencyException` | boolean | Yes | WI-5 §6.2 makes the flag mandatory | WI-5 OI-7 (closed 2026-12-15) |
| `toolManifest` | S-10 | No | Tools used in production | WI-4 SEC-PROV-3 |
| `importRecords` | array of S-11 | No | One per import | WI-4 SEC-PROV-1, SEC-PROV-2 |
| `completenessReport` | object | No | Existing schema; producer's report, re-derived by verifiers | WI-2 |
| `disclosure` | object | Yes | `class` (`private`, `public`, `redacted`), `disclosureProfile` (S-9 `profileId`), `linkedPackageHash` | Schema 0.2, §40 |
| `integrity` | object | Yes | `hashAlgorithm` `SHA-256`, `canonicalization` `RFC8785`, `packageHash` | Schema 0.2 |
| `seal` | S-4 with type `package-seal` | No | Excluded from `packageHash` (§4.10) | WD-12 |
| `compatibility`, `extensions` | object, array | No | Unchanged from Schema 0.2 §9.3, §9.4 | Schema 0.2 |
| `fhirContext`, `otelContext`, `provenanceContext`, `replay` | object | No | Unchanged; not evaluated by v0.3 claims | Schema 0.2 |
| `dbom` | object | No | Not evaluated in v0.3 | N-4 |

Removed from 0.2: `signature`, `verificationProfile`, `verificationResult`, and `integrity.previousRecordHash`, `sequenceNumber`, `ledgerId`, `anchorReference`. Open point: whether `verificationProfile` should survive as the producer's declaration of which claims it asserts (§9, item 4).

Referential rules (MC-3), stated here and checked by vectors:

1. Every `evidenceIds` entry in an event MUST match an `evidenceId` in the manifest (TV-REF-01).
2. Every captured manifest entry MUST be listed by exactly one event (TV-REF-02).
3. Every `artifactReference` MUST resolve to a file in `evidence/` whose hash equals `contentHash`.

### 5.6 Package seal (S-6)

The seal is an S-4 object with `signatureType` `package-seal`, carried in `package.json` as `seal` and also written to `integrity/seal.json` in the container. WI-3 leaves the holder unassigned (OI-7); v0.3 records whatever key signed it and reports the holder's role from its key registration.

### 5.7 Key registration (S-7, `key-registration.schema.json`)

| Field | Type | Req. | Notes |
|---|---|---|---|
| `keyId` | string | Yes | RFC 7638 JWK thumbprint, base64url |
| `publicKey` | JWK | Yes | §4.3 |
| `algorithm` | `ES256` | Yes | |
| `holderRole` | `R-2`, `R-4`, `R-5` | Yes | WI-3 roles |
| `holder` | string | Yes | Organization or component |
| `permittedSignatureTypes` | array | Yes | Subset of the five types |
| `validFrom` | RFC 3339 | Yes | |
| `validUntil` | RFC 3339 | No | |
| `revokedAt` | RFC 3339 | No | Revocation logged in the log is M3 (TV-SIG-02) |

A registration states a key; it does not make the key trusted. Trust comes from the verifier's stated trust anchors, which are input to verification, not part of the package (TV-TRS-01: P-2 `PASS`, P-3 `FAIL`).

### 5.8 Verification result (S-8, `verification-result.schema.json`)

The result reports WI-1 property results first and the Verification Spec v0.2 §53 summary second, as REC-022 and REC-023 require. The six verification-context fields are WI-1 §7.

| Field | Type | Req. | Notes |
|---|---|---|---|
| `resultVersion` | `0.3` | Yes | Verification Spec's `verificationVersion` |
| `packageId`, `packageHash` | string or `null` | Yes | `null` only when the package could not be parsed |
| `verifierIdentity` | object | Yes | WI-1 §7: `name`, `version`, optional `toolManifestHash` (S-10) |
| `verificationScope` | object | Yes | WI-1 §7: `specificationVersion`, `workflowProfile`, `disclosureProfile`, `milestone`, `claimsChecked`, `claimsOutOfScope` |
| `trustPolicy` | object | Yes | WI-1 §7: `trustAnchors` (key IDs supplied to the run), `keyRegistries`, `acceptanceCriteria` |
| `independenceLevel` | enum | Yes | WI-1 §7.3: `self-verified`, `cross-verified`, `independently-verified`, `independently-reviewed` |
| `limitations` | array of string | Yes | WI-1 §7 |
| `verifiedAt`, `verifiedAtSource` | RFC 3339, time source | Yes | WI-1 §7 timestamp and clock source |
| `properties` | object | Yes | `P-1` to `P-6`, each with the WI-1 §6.1 result tokens; P-6 has `time` and `log` aspects |
| `claims` | array | Yes | Each: `claimId`, `result`, `failureCodes`, `explanation` |
| `elementStates` | array | Yes | `evidenceId`, `evidenceClass`, `state` |
| `completenessVerdict` | enum | No | The four WI-2 verdicts; omitted for the unassigned case (WI-2 OI-7) |
| `findings` | array | Yes | `code` (Annex A), `severity`, `object`, `message`; every failure has a code and a human-readable message (MC-11) |
| `status` | enum | Yes | Verification Spec §57 summary, derived from `properties`, never the other way round |

Failure codes are in Annex A (`annex-a-failure-codes.md`).

### 5.9 Disclosure profile (S-9, `disclosure-profile.schema.json`)

| Field | Type | Req. | Notes |
|---|---|---|---|
| `profileId` | string | Yes | `REG`, `APL`, `INT`, `TRV`, or a registered ID |
| `version` | string | Yes | |
| `recipientRole` | string | Yes | |
| `mandatory` | array of `evidenceClass` | Yes | May not be redacted (PR-36; TV-PRV-03) |
| `permitted` | array of `evidenceClass` | Yes | Anything outside `mandatory` and `permitted` is excess (TV-PRV-04) |

The REG, APL, INT and TRV class lists come from privacy model §7.2 and still need counsel review (marked ⚖ there). v0.3 publishes the structure and the TRV profile only.

### 5.10 Tool manifest (S-10) and import record (S-11)

**S-10 `tool-manifest.schema.json`.** Records the tools used to produce evidence (WI-4 SEC-PROV-3) or to verify it (WI-1 MC-9). A package may carry one as `toolManifest`. A verification result cites the hash of its verifier's manifest as `verifierIdentity.toolManifestHash`.

| Field | Type | Req. | Notes |
|---|---|---|---|
| `manifestVersion` | `0.3` | Yes | |
| `purpose` | `production`, `verification` | Yes | |
| `independenceStatements` | array of string | No | For a verifier: the project-policy rules it follows (WI-1 Annex B §B.5.2: VI-2, VI-4, VI-5), each as a sentence |
| `tools` | array | Yes | Each: `name`, `version`, and optionally `role`, `sourceCommit`, `buildHash`, `configurationHash`, `mcpToolHash`, `dependencies` (`name`, `version`, `hash`) |

SEC-PROV-3 requires an MCP tool hash only where an MCP tool was used.

**S-11 `import-record.schema.json`.** The chain-of-custody statement for evidence imported from another system (WI-4 SEC-PROV-1). A package may carry them as `importRecords`.

| Field | Type | Req. | Notes |
|---|---|---|---|
| `importId` | UUID v4 | Yes | |
| `importSource` | string | Yes | Where the evidence came from |
| `importedAt`, `importedAtSource` | RFC 3339, time source | Yes | Not, by itself, a P-6 anchor |
| `transformations` | array of string | Yes | Each transformation applied, or the single entry `none` |
| `verification` | `verified`, `unverified_import` | Yes | SEC-PROV-2. A label, not an element state |
| `sourcePackageHash` | hash | No | When the import was a whole package |
| `evidenceIds` | array of UUID | Yes | The imported elements |

No v0.3 vector exercises S-10 or S-11: neither is among the M2 minimums. Import vectors belong with WI-4 OI-8, which decides what `unverified_import` changes.

## 6. Versions

1. A `0.3` package MUST satisfy this document.
2. A verifier MAY read `0.1` and `0.2` packages. It MUST label them `LEGACY_SUPPORTED`, MUST report every WI-1 property it cannot evaluate as `NOT_EVALUATED`, and MUST NOT report them as conforming to v0.3 (from Schema 0.2 §9.1).
3. Adding an optional field is a minor version. Changing the meaning of a required field is a major version (Architecture v0.3 §39.2).

## 7. Container (WD-11, aligned with Architecture v0.3 §38) **[R-3]**

A package is exchanged as one ZIP file, extension `.adep.zip`:

```
package.json                  S-5
evidence/
  <hex of contentHash>        element and artifact bytes, named by hash, no extension
integrity/
  canonicalization.txt        the single line RFC8785
  package-hash.txt            packageHash, one line
  seal.json                   S-6, when sealed
  anchor-receipt.json         M3
disclosure/
  profile.json                S-9, for public and redacted packages
dbom.json                     optional; not evaluated in v0.3
```

1. Entries MUST be stored with no compression or with DEFLATE. Entry names MUST be UTF-8, MUST NOT contain `..` or begin with `/`, and MUST NOT repeat.
2. Files outside this layout MUST be reported as a finding and MUST NOT affect any property result.
3. A JSON-only package MAY omit `evidence/` when every element is inline.
4. `package-hash.txt` MUST equal `integrity.packageHash`. It exists so a reviewer can check the value without a JSON tool.

## 8. Examples

**Informative.** Every example below is copied from the v0.3 test vectors, so its hashes and signatures are real and can be checked. The keys are the published test keys in `vectors/keys/`; never trust them outside the suite. The verification result in §8.5 was written for this section and validates against S-8.

### 8.1 An event header (S-1)

The seq 2 event of TV-PKG-01: the AI recommendation. It commits three elements through one commitment root and names its recording component.

```json
{
  "eventId": "96825b9b-5f72-4040-94c5-2b2cc8a5794a",
  "chainId": "FEWgB8wQ4KieNKxONYJcYA",
  "seq": 2,
  "prevEventHash": "sha256:ecb14c34836dbebc00f9e0a7036eccbe9519d1c4db04834ca498c7f5bfd27e26",
  "eventType": "ai.recommendation",
  "sourceType": "ai_component",
  "recordedBy": "um-recommender 3.2.0 (synthetic)",
  "claimedTime": "2026-11-02T14:09:00Z",
  "timeSource": "ntp",
  "evidenceIds": [
    "4a9b673e-3e26-41c1-9103-8ce4aeb8728e",
    "cf298fa0-fcaf-4891-ade1-e0bf251a4032",
    "ddf164cd-6aca-439f-8a46-db9a7e7f26e2"
  ],
  "commitmentRoot": "sha256:c61730720585906a4beec24849ffe0d9bfbab4e0ae7be1b6577a99f90c84b362",
  "hashAlgorithm": "SHA-256"
}
```

### 8.2 A disclosed evidence element (S-2)

PA-EC-06, the AI output, in state `present`. The salt is included, so anyone can recompute the commitment (§4.6) from `evidenceType`, `value` and `salt`.

```json
{
  "evidenceId": "4a9b673e-3e26-41c1-9103-8ce4aeb8728e",
  "evidenceClass": "PA-EC-06",
  "evidenceType": "ai_model_output",
  "state": "present",
  "materialToDecision": true,
  "value": {
    "recommendation": "approve",
    "confidence": "0.91",
    "rationale": "Criteria 1 met: pain > 6 weeks despite conservative therapy."
  },
  "commitment": "sha256:77a1db0be90eb5206124cc5a054c96a22892ec690d7ec1bb825a75a848bcaf63",
  "salt": "1r7Wpub8AkBzn_rDL6bE_gBQ_Xh7dsl0KnHbAE3IhQQ"
}
```

### 8.3 An evidence-record signature (S-4)

The deployer's signature on the event in §8.1. The signing input is the RFC 8785 bytes of this object without `value` (§4.9); `target.hash` is the event hash (§4.8).

```json
{
  "signatureId": "574a9f3e-a0a0-4b14-8613-f921fca4719c",
  "signatureType": "evidence-record",
  "target": {
    "kind": "event",
    "id": "96825b9b-5f72-4040-94c5-2b2cc8a5794a",
    "hash": "sha256:6bad1030facc0d834084c1412bc2a1b0f9ae1260c0f83971ad4c53d4d52fe98a"
  },
  "keyId": "Y8IoEmCVHun0u0nI5zs1qFz3l3cy6e4dfradn5vD9RA",
  "algorithm": "ES256",
  "value": "zmVhvpRQvOQP5e6ji1oRyj5czRuUBAzwTAjsjTj3AbV4qVy6UMr2kqwOxod9D0UV2u7Y3LvIdbnCsXSD6KJZPA"
}
```

### 8.4 The package seal (S-6) and a redacted element

The seal of TV-PKG-01 targets `integrity.packageHash` (§4.10):

```json
{
  "signatureId": "82c0ed02-6dec-4580-bd6c-d8636489d344",
  "signatureType": "package-seal",
  "target": {
    "kind": "package",
    "id": "c6a3d4fd-b3aa-4f5f-ba25-0db619d3b64b",
    "hash": "sha256:3ff553cb64dfde1083c89dc9dee0b0acac0bf6dc2afc2740611d65938dafc05c"
  },
  "keyId": "WiqMOaX3ZkEdGVbfDcE2ZwkP_D4l65Jxw1PmeLYKo34",
  "algorithm": "ES256",
  "value": "pgFdTa-muCHOaCfEKHb0VvI8wY1KimzW_S9yD4EWsZXehu0X7GLigvA-HyQPuh8YKa7iJj_PoJc48oEMaCi4BA"
}
```

PA-EC-04 as disclosed in TV-DSC-02 under the TEST-APL profile. The salt and value are gone; the commitment stays and still verifies under the signed event root.

```json
{
  "evidenceId": "7879d789-f4ce-4e8e-baf4-25eee5f31eee",
  "evidenceClass": "PA-EC-04",
  "evidenceType": "ai_model_input",
  "state": "redacted",
  "materialToDecision": true,
  "commitment": "sha256:0eb21164b4de3f8a7d4289e36a8dba675aeaab9fe5eae20b0f20643c4d0d8b9b"
}
```

### 8.5 A verification result (S-8)

A result for TV-PKG-01 at M2. Two of the eleven element states are shown to keep the example short; a real result lists them all.

```json
{
  "resultVersion": "0.3",
  "packageId": "c6a3d4fd-b3aa-4f5f-ba25-0db619d3b64b",
  "packageHash": "sha256:3ff553cb64dfde1083c89dc9dee0b0acac0bf6dc2afc2740611d65938dafc05c",
  "verifierIdentity": {
    "name": "example-verifier",
    "version": "0.0.0-example"
  },
  "verificationScope": {
    "specificationVersion": "0.3.0",
    "workflowProfile": "adep.profile.pa.basic.v0",
    "milestone": "M2",
    "claimsChecked": [
      "C-INT-1",
      "C-INT-2",
      "C-AUT-1",
      "C-AUT-2",
      "C-TRS-2",
      "C-PRV-1",
      "C-PRV-2",
      "C-CMP-1",
      "C-CMP-2"
    ],
    "claimsOutOfScope": [
      "C-AUT-3",
      "C-TMP-1",
      "C-LOG-1"
    ]
  },
  "trustPolicy": {
    "trustAnchors": [
      "Y8IoEmCVHun0u0nI5zs1qFz3l3cy6e4dfradn5vD9RA",
      "mGKS2d4KvAJVxl8LXINw6SeOuysvXTUIA0tD7m9X6t4",
      "WiqMOaX3ZkEdGVbfDcE2ZwkP_D4l65Jxw1PmeLYKo34"
    ]
  },
  "independenceLevel": "independently-verified",
  "limitations": [
    "M2 scope: no transparency log, so P-6 is not evaluated."
  ],
  "verifiedAt": "2026-12-16T21:00:00Z",
  "verifiedAtSource": "ntp",
  "properties": {
    "P-1": "PASS",
    "P-2": "PASS",
    "P-3": "PASS",
    "P-4": "RESOLVED",
    "P-5": "COMPLETE",
    "P-6": {
      "time": "NOT_EVALUATED",
      "log": "NOT_EVALUATED"
    }
  },
  "claims": [
    {
      "claimId": "C-INT-1",
      "result": "PASS"
    },
    {
      "claimId": "C-INT-2",
      "result": "PASS"
    },
    {
      "claimId": "C-AUT-1",
      "result": "PASS"
    },
    {
      "claimId": "C-AUT-2",
      "result": "PASS"
    },
    {
      "claimId": "C-TRS-2",
      "result": "PASS"
    },
    {
      "claimId": "C-PRV-1",
      "result": "RESOLVED"
    },
    {
      "claimId": "C-PRV-2",
      "result": "RESOLVED"
    },
    {
      "claimId": "C-CMP-1",
      "result": "COMPLETE"
    },
    {
      "claimId": "C-CMP-2",
      "result": "COMPLETE"
    }
  ],
  "elementStates": [
    {
      "evidenceId": "d2764074-582a-4c42-a251-bbc0291bb4a2",
      "evidenceClass": "PA-EC-01",
      "state": "present"
    },
    {
      "evidenceId": "e8799d59-bea5-49b0-a166-ae76511a996f",
      "evidenceClass": "PA-EC-02",
      "state": "present"
    }
  ],
  "completenessVerdict": "complete",
  "findings": [],
  "status": "VERIFIED"
}
```

## 9. Points resolved in review

Lining Gao completed the independent review of v0.3.0-rc.1 on 2026-12-17 and reported no major issues. Items 4 to 7 were confirmed as drafted on the same day.

| # | Point | Decision |
|---|---|---|
| R-1 | Commitment input adds a domain tag and the algorithm name, and fixes salts at 32 bytes, beyond WD-08's "salt followed by content" and 128-bit floor | Approved 2026-12-14. Follows privacy model §5.1; 32 bytes meets both A-7 and PR-20 |
| R-2 | Commitment root adds a domain tag to WD-09 | Approved 2026-12-14, for the same reason as R-1 |
| R-3 | Container uses Architecture §38 names (`package.json`, `evidence/`, `integrity/`) instead of WD-11's `manifest.json` and `content/` | Approved 2026-12-14, since N-1 keeps Schema 0.2's names |
| 4 | Keep Schema 0.2 `verificationProfile` as the producer's claim declaration, or drop it | Confirmed 2026-12-17: dropped for v0.3; WI-1 Annex B governs what may be claimed |
| 5 | Element ID field name: Schema 0.2 `evidenceId` versus WI text "element ID" | Confirmed 2026-12-17: keep `evidenceId` (REC-012). WI-2 §3 now carries a terminology note |
| 6 | P-6 tokens appear only from M3; at M2 both aspects are `NOT_EVALUATED` | Confirmed 2026-12-17, as WI-1 |
| 7 | Whether a parse failure yields an S-8 result or only an error | Confirmed 2026-12-17: a verifier yields a result with P-1 `FAIL` and a finding, so failures are always reportable (MC-11) |

## 10. References

- WI-1 Assurance Contract v0.2 draft; WI-2 Completeness v0.2 draft; WI-3 Trust Model v0.2 draft; WI-4 Security and Privacy Baseline v0.1 draft; WI-5 PA Workflow Profile v0 draft
- Evidence Package Schema 0.2; Reference Architecture v0.3 §37 to §40; Independent Verification Specification v0.2 §53 to §57 (Phase 0, unpublished)
- Threat Model v0.1.2; Privacy and Data-Handling Model v0.1 (Phase 0, unpublished)
- RFC 2119, RFC 8174, RFC 3339, RFC 4648 §5, RFC 7517, RFC 7518, RFC 7638, RFC 8785
