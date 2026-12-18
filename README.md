# Open ADEP — Open AI Decision Evidence Protocol

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24540838.svg)](https://doi.org/10.5281/zenodo.24540838)

**Status: v0.3.1, released December 17, 2026.** Independently reviewed. v0.3.1 has the same specification and schemas as `v0.3.0` and corrects its release packaging; use `v0.3.1`. The release before v0.3 is `v0.2.0-phase0`.

**Open ADEP** is an open, vendor-neutral specification and JSON Schema suite for **verifiable decision evidence packages** in high-stakes, AI-assisted workflows, with an initial focus on **healthcare prior authorization (PA)**.

This repository contains the normative specification drafts, the wire format and JSON Schemas (Draft 2020-12), a public conformance test suite, and the tools that generate and check it.

### What v0.3 adds

v0.2 defined *what* an evidence package must prove. v0.3 defines *the bytes*, so independent implementations can produce and verify the same packages:

- **WI-6 Wire Format** (Evidence Package Schema 0.3): canonical form (RFC 8785), hashes, salted element commitments, commitment roots, event chains, signatures, package seal and the `.adep.zip` container.
- **Eleven new JSON Schemas** (S-1 to S-11) for events, elements, signatures, the package and seal, key registrations, verification results, disclosure profiles, tool manifests and import records.
- **47 M2 test vectors** for prior authorization, each with its inputs, expected results and a README, plus a catalog of all 64 vectors (`vectors/CATALOG.md`).
- **Failure codes** (WI-6 Annex A) so every verifier reports the same defect the same way.
- **Verifier-independence rules** (WI-1 Annex B §B.5.1 and §B.5.2): the clean-room reference verifier shares no code, language or JSON library with any producing implementation.

---

## Architectural Overview: How & Why Decision Reconstruction Works

Auditability in AI-assisted healthcare decisions fails when logs only record *that* an algorithm ran, without preserving *what clinical evidence, coverage policy, model version, and human review* produced the determination. Open ADEP solves this by standardizing a **decision evidence package** that supports independent, third-party **decision reconstruction** without requiring access to proprietary system internals.

### 1. Healthcare Decision-Reconstruction Semantics
A reconstructible prior-authorization evidence package binds together the discrete artifacts required to explain a determination:
- **Request & Clinical Context:** Initial PA request receipt (`PA-EC-01`) and supporting clinical documentation/records (`PA-EC-02`).
- **Policy & Criteria Binding:** The exact version of the payer's applicable coverage policy or clinical criteria (`PA-EC-03`) evaluated at the time of decision.
- **AI Model Provenance:** Exact model inputs (`PA-EC-04`), model identification/version/configuration (`PA-EC-05`), and model outputs/recommendations (`PA-EC-06`), plus optional agentic delegation and tool-invocation records (`PA-EC-20`–`PA-EC-24`).
- **Human Clinical Review Attestations:** Explicit records of reviewer assignment (`PA-EC-07`) and human review action—accept, modify, or override (`PA-EC-08`)—alongside the final determination (`PA-EC-09`) and rationale (`PA-EC-10`).
- **Downstream & Exception Artifacts:** Requestor notification (`PA-EC-11`), appeal receipts (`PA-EC-12`), adverse determination notices (`PA-EC-13`), external timestamp anchors (`PA-EC-14`), and coverage indicators (`PA-EC-15`), with defined semantics for urgent, emergency-exception, and retrospective review paths.

### 2. Cross-Organization Evidence Graphs & Privacy Boundaries
Prior-authorization decisions routinely span multiple independent organizations: **payers/insurers**, **delegated utilization-management (UM) entities**, **AI model vendors**, **clinical reviewers**, and **external transparency/timestamping services**. Open ADEP models this via:
- **10 Distinct Trust-Model Roles (`R-1`–`R-10`)** and a **Separation-of-Duties Matrix** ensuring no single party can unilaterally forge, countersign, or self-verify an evidence chain.
- **5 Signature Scopes:** Evidence-record signatures, institutional co-signatures, continuity counter-signatures, package seals, and transparency-log inclusion receipts.
- **Boundary-Preserving Verification:** Clinical content (PHI) can remain inside the evidence custodian's boundary while headers, salted hashes, and privacy-preserving commitments cross organizational boundaries (`PRV-MIN-1`, `PRV-DSC-1`–`4`, `PRV-BND-1`–`3`), allowing an independent clean-room verifier to check structural integrity and completeness without inspecting raw clinical text (`redacted` state).

### 3. Cryptographically Valid vs. Decision-Sufficient Verification
A central principle of Open ADEP is that **cryptographic integrity does not imply decision completeness**:
- **Independent Assurance Properties (`P-1`–`P-6`):** Integrity (`P-1`), Authenticity (`P-2`), Signer Trust (`P-3`), Provenance (`P-4`), Completeness (`P-5`), and Temporal Ordering/Anchoring (`P-6`) are evaluated independently.
- **Seven Evidence-Element States:** Every expected evidence class is explicitly classified as `present`, `redacted`, `excluded`, `expected_not_captured`, `unavailable`, `arrived_late`, or `disposed`.
- **Four Completeness Verdicts & Claim Hierarchy:** A package whose hashes and signatures all `PASS` (`P-1`/`P-2`) can still receive `incomplete_documented` or `incomplete_undocumented` under `P-5` if expected clinical records, policy versions, or human-review attestations were not captured. Completeness claims are always qualified (`Scope-complete`, `Scope-complete with documented gaps`, `Coverage-reconciled`, or `Indeterminate`) relative to the declared scope and workflow profile.

---

## Repository Contents

### Specifications (`spec/`)

| Work Item | Document | Description |
|---|---|---|
| **WI-1** | [assurance-contract-v02-draft.md](spec/WI-1-assurance-contract/assurance-contract-v02-draft.md) | Core assurance contract: 6 properties (`P-1`–`P-6`), 4 non-goals (`NG-1`–`NG-4`), 12 verifiable claims, verification context, and milestone mapping. |
| **WI-1 Annex A** | [m2-conformance-profile-annex.md](spec/WI-1-assurance-contract/m2-conformance-profile-annex.md) | M2 conformance profile (`MC-1`–`MC-11`). |
| **WI-1 Annex B** | [conformance-claims-policy-annex.md](spec/WI-1-assurance-contract/conformance-claims-policy-annex.md) | Permissible conformance claims, assessment policy, and clean-room verifier rules. |
| **WI-2** | [completeness-requirements-v02-draft.md](spec/WI-2-completeness-requirements/completeness-requirements-v02-draft.md) | Scope declaration (7 elements), 7 evidence-element states, completeness report (8 fields, 4 verdicts), coverage indicators (`CI-1`–`CI-6`), claim hierarchy, and integrity–completeness matrix. |
| **WI-3** | [trust-model-v02-draft.md](spec/WI-3-trust-model/trust-model-v02-draft.md) | 10 trust-model roles (`R-1`–`R-10`), role-separation matrix, 5 signature scopes, and trust requirements (`TM-1`–`TM-7`). |
| **WI-4** | [security-privacy-baseline-v01-draft.md](spec/WI-4-security-privacy-baseline/security-privacy-baseline-v01-draft.md) | 35 security and privacy requirements (`SEC-CRYPTO`, `SEC-INTEG`, `SEC-PROV`, `SEC-TEMP`, `SEC-OPS`, `PRV-MIN`, `PRV-DSC`, `PRV-ID`, `PRV-BND`). |
| **WI-5** | [pa-workflow-profile-v0-draft.md](spec/WI-5-pa-workflow-profile/pa-workflow-profile-v0-draft.md) | Basic Prior-Authorization workflow profile (`adep.profile.pa.basic.v0`): 15 core classes (`PA-EC-01`–`15`), 5 agentic classes (`PA-EC-20`–`24`), temporal ordering, exception paths, and versioning. |
| **WI-6** | [wire-format-v0-draft.md](spec/WI-6-wire-format/wire-format-v0-draft.md) | Wire format and Evidence Package Schema 0.3: encodings, object field tables, container, examples. **New in v0.3.** |
| **WI-6 Annex A** | [annex-a-failure-codes.md](spec/WI-6-wire-format/annex-a-failure-codes.md) | Failure codes reported in verification results. **New in v0.3.** |

### JSON Schemas (`schemas/`, Draft 2020-12)

| Schema | `$id` | Defines |
|---|---|---|
| [scope-declaration](schemas/scope-declaration.schema.json) | `urn:open-adep:wi2:scope-declaration` | Scope declaration (WI-2) |
| [evidence-element-state](schemas/evidence-element-state.schema.json) | `urn:open-adep:wi2:evidence-element-state` | The seven element states (WI-2) |
| [completeness-report](schemas/completeness-report.schema.json) | `urn:open-adep:wi2:completeness-report` | Completeness report (WI-2) |
| [expected-evidence-classes](schemas/expected-evidence-classes.schema.json) | `urn:open-adep:wi5:expected-evidence-classes` | PA evidence class identifiers (WI-5) |
| [common](schemas/common.schema.json) | `urn:open-adep:wi6:common` | Shared value types, including commitments (S-3) |
| [event-header](schemas/event-header.schema.json) | `urn:open-adep:wi6:event-header` | S-1 event header |
| [evidence-element](schemas/evidence-element.schema.json) | `urn:open-adep:wi6:evidence-element` | S-2 evidence element |
| [signature](schemas/signature.schema.json) | `urn:open-adep:wi6:signature` | S-4 signature |
| [evidence-package](schemas/evidence-package.schema.json) | `urn:open-adep:wi6:evidence-package` | S-5 package, version 0.3 |
| [package-seal](schemas/package-seal.schema.json) | `urn:open-adep:wi6:package-seal` | S-6 package seal |
| [key-registration](schemas/key-registration.schema.json) | `urn:open-adep:wi6:key-registration` | S-7 key registration |
| [verification-result](schemas/verification-result.schema.json) | `urn:open-adep:wi6:verification-result` | S-8 verification result |
| [disclosure-profile](schemas/disclosure-profile.schema.json) | `urn:open-adep:wi6:disclosure-profile` | S-9 disclosure profile |
| [tool-manifest](schemas/tool-manifest.schema.json) | `urn:open-adep:wi6:tool-manifest` | S-10 tool manifest |
| [import-record](schemas/import-record.schema.json) | `urn:open-adep:wi6:import-record` | S-11 import record |

Schemas check structure only. Hashes, signatures, references and completeness are checked by verifiers.

### Test vectors (`vectors/`)

- [CATALOG.md](vectors/CATALOG.md) — every vector: construction, expected result in WI-1 property terms, claim, minimum and status.
- `vectors/TV-*/` — 47 M2 vectors. Each has `input/` (what a verifier receives: one or more `.adep.zip` containers and the trust anchors), `expected.json`, `README.md`, and `view/` (a readable copy of each `package.json`, not an input).
- `vectors/keys/` — the test keys that sign the vectors. Their private halves are published on purpose. **Never trust them outside this suite.**

### Tools (`tools/`)

- `generate-vectors/` — regenerates every vector from published inputs. Deterministic: two runs give byte-identical files. Independent of adep-core and of any verifier.
- `check-vectors/` — checks each vector's layout and validates every `package.json` against the schemas. It contains no verification logic.

```
pip install rfc8785 "cryptography>=43" "jsonschema>=4.18"
python3 tools/generate-vectors/generate.py .
python3 tools/check-vectors/check_vectors.py .
```

### Using the vectors

An implementation conforms to the v0.3 M2 suite when, for every M2 vector, it reports the property results and failure codes in `expected.json`. The permitted wording of that claim is in WI-1 Annex B §B.3: "conforms to the Open ADEP v0.3 M2 test suite", not "certified" or "compliant". Disagreements are reported as `spec-defect`, `impl-defect` or `vector-defect` issues.

---

## Release Integrity & Verification

`RELEASE_MANIFEST.json` records the SHA-256 digest of every specification and schema file in a release, and is anchored with OpenTimestamps (`RELEASE_MANIFEST.json.ots`). From v0.3.1 it also covers the test vectors and tools. Earlier manifests and their receipts are kept in `releases/`.

## Licence

Apache-2.0. See [LICENSE.txt](LICENSE.txt).
