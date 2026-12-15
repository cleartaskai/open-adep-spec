#!/usr/bin/env python3
"""Open ADEP v0.3 test-vector generator.

Builds the vectors in vectors/ from the definitions in vectors/CATALOG.md and the
construction rules in spec/WI-6-wire-format. It does not use adep-core or any
verifier code (WI-1 Annex B independence).

Everything is deterministic: salts, identifiers and private keys are derived from
SEED with HMAC-SHA256, and ES256 signatures use RFC 6979 deterministic nonces.
Running it twice produces byte-identical output. The keys are TEST KEYS ONLY.

Usage: python3 generate.py <repo-root>
Requires: rfc8785, cryptography (>= 43).
"""
import base64, copy, hashlib, hmac, io, json, os, shutil, sys, unicodedata, zipfile
import rfc8785
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

SEED = b"open-adep/v0.3/test-vectors/2026-12"
GEN_VERSION = "0.3.0-draft.1"
P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
DOMAIN_ELEMENT = b"OpenADEP-v0/element"
DOMAIN_ROOT = b"OpenADEP-v0/root"


# ---------------------------------------------------------------- primitives
def drv(label, n=32):
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(SEED, f"{label}#{i}".encode(), hashlib.sha256).digest()
        i += 1
    return out[:n]


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def uuid4(label):
    b = bytearray(drv("uuid/" + label, 16))
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    h = b.hex()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def H(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def jcs(obj):
    return rfc8785.dumps(obj)


def ts(minute, second=0):
    """Case clock: 2026-11-02T14:00:00Z plus minutes."""
    h, m = 14 + minute // 60, minute % 60
    return f"2026-11-02T{h:02d}:{m:02d}:{second:02d}Z"


def commitment(salt, evidence_type, value=None, content_hash=None, committed_bytes=None):
    """WI-6 §4.6."""
    if committed_bytes is None:
        body = {"evidenceType": evidence_type}
        body.update({"value": value} if content_hash is None else {"contentHash": content_hash})
        committed_bytes = jcs(body)
    return H(DOMAIN_ELEMENT + b"\x00" + b"SHA-256" + b"\x00" + salt + committed_bytes)


def commitment_root(commitments_in_id_order):
    """WI-6 §4.7."""
    return H(DOMAIN_ROOT + b"\x00" + jcs(commitments_in_id_order))


# ---------------------------------------------------------------- keys
class Key:
    def __init__(self, label, holder, role, types):
        d = int.from_bytes(drv("key/" + label, 48), "big") % (P256_N - 1) + 1
        self.label, self.holder, self.role, self.types = label, holder, role, types
        self.sk = ec.derive_private_key(d, ec.SECP256R1())
        nums = self.sk.public_key().public_numbers()
        self.x, self.y = b64u(nums.x.to_bytes(32, "big")), b64u(nums.y.to_bytes(32, "big"))
        self.d = b64u(d.to_bytes(32, "big"))
        # RFC 7638 thumbprint: required members, lexicographic, no whitespace
        tp = json.dumps({"crv": "P-256", "kty": "EC", "x": self.x, "y": self.y}, separators=(",", ":"), sort_keys=True)
        self.key_id = b64u(hashlib.sha256(tp.encode()).digest())

    def sign(self, data):
        der = self.sk.sign(data, ec.ECDSA(hashes.SHA256(), deterministic_signing=True))
        r, s = decode_dss_signature(der)
        return b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))

    def registration(self):
        return {"keyId": self.key_id, "publicKey": {"kty": "EC", "crv": "P-256", "x": self.x, "y": self.y},
                "algorithm": "ES256", "holderRole": self.role, "holder": self.holder,
                "permittedSignatureTypes": self.types, "validFrom": "2026-10-01T00:00:00Z"}

    def jwk_private(self):
        return {"kty": "EC", "crv": "P-256", "x": self.x, "y": self.y, "d": self.d, "kid": self.key_id,
                "use": "sig", "alg": "ES256", "note": "TEST KEY ONLY. Never trust outside the Open ADEP vector suite."}


DEPLOYER = Key("deployer", "Northwind Test Health Plan (synthetic)", "R-2", ["evidence-record"])
WITNESS = Key("witness", "Open ADEP test continuity service", "R-4", ["continuity-counter-signature"])
SEALER = Key("sealer", "Northwind Test Health Plan records office (synthetic)", "R-2", ["package-seal"])
OUTSIDER = Key("outsider", "Unlisted signer (not a trust anchor)", "R-2", ["evidence-record"])
TRUST_ANCHORS = [DEPLOYER.key_id, WITNESS.key_id, SEALER.key_id]


def make_signature(key, sig_type, target, label, algorithm="ES256", signing_bytes=None):
    """WI-6 §4.9: sign the JCS bytes of the signature object without value."""
    sig = {"signatureId": uuid4("sig/" + label), "signatureType": sig_type, "target": target,
           "keyId": key.key_id, "algorithm": algorithm}
    sig["value"] = key.sign(signing_bytes if signing_bytes is not None else jcs(sig))
    return sig


# ---------------------------------------------------------------- case model
POLICY_DOC = (b"Northwind Test Health Plan - Medical Policy MP-ORTHO-114 v7 (synthetic)\n"
              b"Lumbar MRI is medically necessary when low back pain persists > 6 weeks despite\n"
              b"conservative therapy, or when red-flag symptoms are documented.\n")
MODEL_CARD = (b"Model card (synthetic): um-recommender 3.2.0\n"
              b"Purpose: recommend approve/refer for outpatient imaging prior authorization.\n"
              b"Not used to deny without human review.\n")
CLINICAL_NOTE = (b"%PDF-1.4 synthetic clinical note placeholder\n"
                 b"Patient: SYNTHETIC-0001. 8 weeks lumbar pain; 6 weeks physical therapy; no improvement.\n")


def normal_flow(policy_hash=None, model_card_hash=None, with_review=True, ai_rationale=None):
    """Basic PA case, normal flow (WI-5 §3, §4). Returns a list of event specs."""
    policy_hash = policy_hash or H(POLICY_DOC)
    model_card_hash = model_card_hash or H(MODEL_CARD)
    ev = [
        ("pa.request.received", "intake_system", "um-intake 5.1 (synthetic)", 0, [
            ("PA-EC-01", "x12_278_request", {"requestId": "PA-SYN-0001", "service": "72148 MRI lumbar spine",
                                             "requestingProvider": "NPI-SYNTHETIC-1", "member": "SYNTHETIC-0001"}, None),
            ("PA-EC-02", "clinical_note", None, ("application/pdf", CLINICAL_NOTE))]),
        ("policy.applied", "policy_engine", "criteria-engine 2.4 (synthetic)", 5, [
            ("PA-EC-03", "coverage_policy_reference", {"policyId": "MP-ORTHO-114", "version": "7",
                                                       "artifactId": "policy-MP-ORTHO-114-v7", "policyDocumentHash": policy_hash}, None)]),
        ("ai.recommendation", "ai_component", "um-recommender 3.2.0 (synthetic)", 9, [
            ("PA-EC-04", "ai_model_input", {"features": {"painWeeks": 8, "conservativeTherapyWeeks": 6, "redFlags": False}}, None),
            ("PA-EC-05", "ai_model_identification", {"modelId": "um-recommender", "version": "3.2.0",
                                                     "artifactId": "modelcard-um-recommender-3.2.0", "modelCardHash": model_card_hash}, None),
            ("PA-EC-06", "ai_model_output", {"recommendation": "approve", "confidence": "0.91",
                                             "rationale": ai_rationale or "Criteria 1 met: pain > 6 weeks despite conservative therapy."}, None)]),
    ]
    if with_review:
        ev += [
            ("review.assigned", "workflow_system", "um-workqueue 4.0 (synthetic)", 15, [
                ("PA-EC-07", "reviewer_assignment", {"reviewerRole": "nurse_reviewer", "reviewer": "REVIEWER-SYN-7"}, None)]),
            ("review.action", "human_reviewer", "REVIEWER-SYN-7", 32, [
                ("PA-EC-08", "review_action", {"action": "accept", "note": "Agree with recommendation."}, None)]),
        ]
    ev += [
        ("determination.issued", "um_system", "um-core 9.3 (synthetic)", 40, [
            ("PA-EC-09", "final_determination", {"determination": "approve", "authorizationNumber": "AUTH-SYN-0001"}, None),
            ("PA-EC-10", "determination_rationale", {"text": "Approved under MP-ORTHO-114 v7 criterion 1."}, None)]),
        ("notification.sent", "correspondence_system", "notify 2.0 (synthetic)", 45, [
            ("PA-EC-11", "requestor_notification", {"channel": "portal", "recipient": "NPI-SYNTHETIC-1"}, None)]),
        ("chain.seal", "um_system", "um-core 9.3 (synthetic)", 46, []),
    ]
    return ev


class Case:
    """An evidence chain plus its elements, files and artifacts, before packaging."""

    def __init__(self, label, flow, expected_classes=None):
        self.label = label
        self.chain_id = b64u(drv("chain/" + label, 16))
        self.files = {}          # hex -> bytes
        self.artifacts = [
            {"artifactId": "policy-MP-ORTHO-114-v7", "contentHash": H(POLICY_DOC), "mediaType": "text/plain",
             "path": "evidence/" + H(POLICY_DOC)[7:], "sizeBytes": len(POLICY_DOC)},
            {"artifactId": "modelcard-um-recommender-3.2.0", "contentHash": H(MODEL_CARD), "mediaType": "text/plain",
             "path": "evidence/" + H(MODEL_CARD)[7:], "sizeBytes": len(MODEL_CARD)},
        ]
        self.files[H(POLICY_DOC)[7:]] = POLICY_DOC
        self.files[H(MODEL_CARD)[7:]] = MODEL_CARD
        self.events = []         # dicts: header, elements, signatures
        for i, (etype, src, rec, minute, elems) in enumerate(flow):
            elements = [self._element(cls, etype_, value, file_) for cls, etype_, value, file_ in elems]
            header = {"eventId": uuid4(f"{label}/event/{i}"), "chainId": self.chain_id, "seq": i,
                      "prevEventHash": None, "eventType": etype, "sourceType": src, "recordedBy": rec,
                      "claimedTime": ts(minute), "timeSource": "ntp", "evidenceIds": [],
                      "commitmentRoot": None, "hashAlgorithm": "SHA-256"}
            self.events.append({"header": header, "elements": elements, "signatures": []})
        self.expected_classes = expected_classes or sorted(
            {e["evidenceClass"] for ev in self.events for e in ev["elements"]})
        self.relink()

    def _element(self, cls, etype, value, file_):
        eid = uuid4(f"{self.label}/element/{cls}")
        salt = drv(f"salt/{self.label}/{cls}")
        el = {"evidenceId": eid, "evidenceClass": cls, "evidenceType": etype, "state": "present",
              "materialToDecision": True}
        if file_ is None:
            el["value"] = value
            el["commitment"] = commitment(salt, etype, value=value)
        else:
            media, data = file_
            ch = H(data)
            self.files[ch[7:]] = data
            el.update({"contentHash": ch, "mediaType": media, "artifactReference": "evidence/" + ch[7:]})
            el["commitment"] = commitment(salt, etype, content_hash=ch)
        el["salt"] = b64u(salt)
        return el

    def element(self, cls):
        for ev in self.events:
            for el in ev["elements"]:
                if el["evidenceClass"] == cls:
                    return ev, el
        raise KeyError(cls)

    def reroot(self, ev):
        ev["elements"].sort(key=lambda e: e["evidenceId"])
        ev["header"]["evidenceIds"] = [e["evidenceId"] for e in ev["elements"]]
        ev["header"]["commitmentRoot"] = commitment_root([e["commitment"] for e in ev["elements"] if "commitment" in e])

    def relink(self, resign=True):
        """Recompute roots, hash links and both event signatures, in chain order."""
        prev = None
        for i, ev in enumerate(self.events):
            ev["header"]["seq"] = i
            ev["header"]["prevEventHash"] = prev
            self.reroot(ev)
            prev = event_hash(ev["header"])
            if resign:
                self.sign_event(ev)

    def sign_event(self, ev, keys=("deployer", "witness")):
        target = {"kind": "event", "id": ev["header"]["eventId"], "hash": event_hash(ev["header"])}
        sigs = []
        if "deployer" in keys:
            sigs.append(make_signature(DEPLOYER, "evidence-record", target, f"{self.label}/{target['id']}/deployer"))
        if "witness" in keys:
            sigs.append(make_signature(WITNESS, "continuity-counter-signature", target, f"{self.label}/{target['id']}/witness"))
        ev["signatures"] = sigs


def event_hash(header):
    return H(jcs(header))


def scope_declaration(case, end="2026-11-02T15:00:00Z"):
    return {"workflowProfileReference": "adep.profile.pa.basic.v0", "declaredCollectionScope":
            "Prior-authorization case PA-SYN-0001 from request receipt to requestor notification (synthetic).",
            "expectedEvidenceClasses": case.expected_classes, "collectionStartTime": "2026-11-02T13:55:00Z",
            "collectionEndTime": end, "scopeVersion": "1"}


def package_hash(pkg):
    p = copy.deepcopy(pkg)
    p.pop("seal", None)
    p.get("integrity", {}).pop("packageHash", None)
    return H(jcs(p))


def pct(a, b):
    x = round(100 * a / max(1, b), 2)
    return int(x) if x == int(x) else x


def build_package(case, label, seal=True, disclosure=None, completeness=True, extra=None):
    pkg = {
        "packageVersion": "0.3",
        "packageId": uuid4(f"package/{label}"),
        "createdAt": "2026-11-02T14:47:00Z", "createdAtSource": "ntp",
        "issuer": "Northwind Test Health Plan (synthetic)",
        "profile": {"profileId": "ADEP-HEALTH-PA", "coreVersion": "0.3", "sectorProfile": "adep.profile.pa.basic.v0"},
        "evidenceTier": "audit-grade",
        "decision": {"decisionId": "PA-SYN-0001", "decisionType": "prior-authorization",
                     "decisionTimestamp": "2026-11-02T14:40:00Z", "outcome": "approve"},
        "scopeDeclaration": scope_declaration(case),
        "events": [ev["header"] for ev in case.events],
        "evidenceManifest": [el for ev in case.events for el in ev["elements"]],
        "artifacts": case.artifacts,
        "signatures": [s for ev in case.events for s in ev["signatures"]],
        "keyRegistrations": [k.registration() for k in (DEPLOYER, WITNESS, SEALER)],
        "emergencyException": False,
        "disclosure": disclosure or {"class": "private"},
        "integrity": {"hashAlgorithm": "SHA-256", "canonicalization": "RFC8785", "packageHash": None},
    }
    if completeness:
        present = sorted({el["evidenceClass"] for el in pkg["evidenceManifest"] if el["state"] == "present"})
        pkg["completenessReport"] = {
            "profileReference": "adep.profile.pa.basic.v0",
            "scopeCoverage": {"presentClasses": present,
                              "percentage": pct(len(present), len(case.expected_classes))},
            "gapList": [], "exclusionList": [], "redactionList": [], "disposalList": [],
            "completenessVerdict": "complete",
            "assessmentLimitations": "Cannot detect evidence that never reached a capture point (NG-2). Synthetic test case."}
    if extra:
        pkg.update(extra)
    return finalize(pkg, label, seal)


def finalize(pkg, label, seal=True):
    pkg["integrity"]["packageHash"] = package_hash(pkg)
    pkg.pop("seal", None)
    if seal:
        pkg["seal"] = make_signature(SEALER, "package-seal",
                                     {"kind": "package", "id": pkg["packageId"], "hash": pkg["integrity"]["packageHash"]},
                                     f"{label}/seal")
    return pkg


# ---------------------------------------------------------------- container
def package_json_bytes(pkg):
    return (json.dumps(pkg, indent=2, ensure_ascii=False) + "\n").encode()


def write_container(path, pkg, files, package_json=None, extra_files=None):
    """WI-6 §7. Deterministic ZIP: fixed dates, stored entries, sorted names."""
    entries = {"package.json": package_json if package_json is not None else package_json_bytes(pkg),
               "integrity/canonicalization.txt": b"RFC8785\n",
               "integrity/package-hash.txt": (str(pkg.get("integrity", {}).get("packageHash")) + "\n").encode()}
    if "seal" in pkg:
        entries["integrity/seal.json"] = (json.dumps(pkg["seal"], indent=2) + "\n").encode()
    needed = {a["path"].split("/", 1)[1] for a in pkg.get("artifacts", [])}
    needed |= {e["artifactReference"].split("/", 1)[1] for e in pkg.get("evidenceManifest", []) if "artifactReference" in e}
    for hx in sorted(needed):
        if hx in files:
            entries["evidence/" + hx] = files[hx]
    entries.update(extra_files or {})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name in sorted(entries):
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.external_attr = 0o644 << 16
            zi.create_system = 3
            z.writestr(zi, entries[name])
    with open(path, "wb") as f:
        f.write(buf.getvalue())


# ---------------------------------------------------------------- vectors
M2_PASS = {"P-1": "PASS", "P-2": "PASS", "P-3": "PASS", "P-4": "RESOLVED", "P-5": "COMPLETE",
           "P-6": {"time": "NOT_EVALUATED", "log": "NOT_EVALUATED"}}
OTHERS_RULE = ("Every property not listed here must still be reported and must not be FAIL, MISMATCH, "
               "INCOMPLETE or INCONSISTENT (CATALOG.md §1).")


class Vector:
    def __init__(self, vid, title, claims, minimum, construction):
        self.vid, self.title, self.claims, self.minimum, self.construction = vid, title, claims, minimum, construction
        self.inputs, self.expected, self.views = {}, {}, {}


def base_case(label="base", **kw):
    return Case(label, normal_flow(**kw))


def v_pkg01():
    c = base_case()
    pkg = build_package(c, "TV-PKG-01")
    v = Vector("TV-PKG-01", "Normal-flow prior-authorization package, approved, sealed",
               ["C-INT-1", "C-INT-2", "C-AUT-1", "C-AUT-2", "C-TRS-2", "C-PRV-1", "C-PRV-2", "C-CMP-1", "C-CMP-2"],
               "MC-1, MC-4, MC-5, MC-6, MC-9",
               "Seven events on one chain (request, policy, AI recommendation, reviewer assignment, review action, "
               "determination, notification) plus a chain.seal event. Each event has an evidence-record signature and "
               "a continuity counter-signature. The package is sealed. All eleven expected classes PA-EC-01 to PA-EC-11 are present.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": M2_PASS, "completenessVerdict": "complete", "failureCodes": [],
                  "note": "Positive case. P-6 is NOT_EVALUATED at M2."}
    return v, c, pkg


def v_int01():
    c = base_case()
    ev, el = c.element("PA-EC-09")
    el["value"] = {**el["value"], "determination": "approvf"}   # 'e' (0x65) -> 'f' (0x66): one byte
    # commitment, root, chain and signatures are NOT recomputed: the element no longer matches its commitment
    pkg = build_package(c, "TV-INT-01")
    v = Vector("TV-INT-01", "One byte flipped in a committed element", ["C-INT-1"], "MC-4",
               "Start from the TV-PKG-01 case. In PA-EC-09 change the value 'approve' to 'approvf' (one byte, 0x65 to 0x66). "
               "The element's commitment, the event root, the chain and the event signatures are left as they were. "
               "The package hash and seal are recomputed, so the only defect is the commitment mismatch.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-001"], "failingObject": el["evidenceId"]}
    return v


def v_int02():
    c = base_case()
    ev, el = c.element("PA-EC-09")
    el["value"] = {**el["value"], "determination": "deny"}
    salt = drv("salt/base/PA-EC-09")
    el["commitment"] = commitment(salt, el["evidenceType"], value=el["value"])
    old_witness = [s for s in ev["signatures"] if s["signatureType"] == "continuity-counter-signature"][0]
    c.reroot(ev)
    c.sign_event(ev, keys=("deployer",))       # re-signed with the deployer key only
    ev["signatures"].append(old_witness)        # witness signature kept, now over the old hash
    pkg = build_package(c, "TV-INT-02")
    v = Vector("TV-INT-02", "Event modified and re-signed with the deployer key only", ["C-INT-2", "C-AUT-2"], "MC-4",
               "Start from the TV-PKG-01 case. Change PA-EC-09 from approve to deny, recompute its commitment and the "
               "event's commitment root, and re-sign the event with the deployer key only. The continuity counter-signature "
               "is kept unchanged, so it still targets the old event hash. The next event's prevEventHash is not updated.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "FAIL", "P-2": "FAIL"}, "claims": {"C-INT-2": "FAIL", "C-AUT-2": "FAIL"},
                  "failureCodes": ["ADEP-INT-002", "ADEP-AUT-001"], "failingObject": ev["header"]["eventId"]}
    return v


def v_int03():
    c = base_case()
    other = Case("other-chain", normal_flow())
    i = 3   # review.assigned
    c.events[i] = copy.deepcopy(other.events[i])   # header, elements and both signatures from chain B
    pkg = build_package(c, "TV-INT-03")
    v = Vector("TV-INT-03", "Valid event copied from another chain", ["C-INT-1"], "MC-4",
               "Build a second, independent case with its own chainId. Copy its seq 3 event (review.assigned), with its "
               "element and both valid signatures, over the seq 3 event of the TV-PKG-01 case. Nothing else changes.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-004", "ADEP-INT-002"],
                  "failingObject": c.events[i]["header"]["eventId"],
                  "note": "Each copied signature verifies over the copied header, so P-2 for that event is not the failure; the chain binding is."}
    return v


def v_sig01():
    c = base_case()
    ev = c.events[2]
    ev["signatures"] = [s for s in ev["signatures"] if s["signatureType"] != "continuity-counter-signature"]
    pkg = build_package(c, "TV-SIG-01")
    v = Vector("TV-SIG-01", "Continuity counter-signature removed", ["C-AUT-2"], "MC-4",
               "Start from the TV-PKG-01 case and remove the continuity counter-signature from the seq 2 event "
               "(ai.recommendation). The package hash and seal are recomputed.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-2": "FAIL"}, "claims": {"C-AUT-2": "FAIL"}, "failureCodes": ["ADEP-AUT-003"],
                  "failingObject": ev["header"]["eventId"]}
    return v


def v_sig03():
    c = base_case()
    ev = c.events[5]
    s = [s for s in ev["signatures"] if s["signatureType"] == "evidence-record"][0]
    s["algorithm"] = "none"
    pkg = build_package(c, "TV-SIG-03")
    v = Vector("TV-SIG-03", "Signature algorithm identifier is none", ["C-AUT-1"], "MC-4, MC-5",
               "Start from the TV-PKG-01 case. On the evidence-record signature of the seq 5 event (determination.issued) "
               "set algorithm to 'none'. The value is left as it was.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-2": "FAIL"}, "claims": {"C-AUT-1": "FAIL"}, "failureCodes": ["ADEP-AUT-002"],
                  "failingObject": s["signatureId"]}
    return v


def v_omi02():
    c = base_case()
    c.events = c.events[:-2]          # drop notification.sent and chain.seal
    c.expected_classes = [f"PA-EC-{i:02d}" for i in range(1, 12)]
    pkg = build_package(c, "TV-OMI-02", seal=False, completeness=False)
    v = Vector("TV-OMI-02", "Tail events removed; no seal", ["C-CMP-1"], "MC-6",
               "Start from the TV-PKG-01 case and remove the last two events (notification.sent with PA-EC-11, and chain.seal). "
               "The scope still expects PA-EC-01 to PA-EC-11. No package seal and no producer completeness report.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "PASS", "P-5": "INCOMPLETE"}, "claims": {"C-CMP-1": "INCOMPLETE"},
                  "elementStates": {"PA-EC-11": "expected_not_captured"},
                  "failureCodes": ["ADEP-CMP-001", "ADEP-CMP-002"],
                  "note": "The remaining chain is intact, so P-1 is PASS. P-5 is INCOMPLETE because PA-EC-11 is absent and the chain is not sealed."}
    return v


def v_pol(vid):
    other = b"Northwind Test Health Plan - Medical Policy MP-ORTHO-114 v6 (synthetic, superseded)\n"
    other_card = b"Model card (synthetic): um-recommender 3.1.4\n"
    c = base_case()
    if vid == "TV-POL-01":
        a = c.artifacts[0]; data = other; what = "policy"; cls = "PA-EC-03"
    else:
        a = c.artifacts[1]; data = other_card; what = "model card"; cls = "PA-EC-05"
    a["contentHash"], a["path"], a["sizeBytes"] = H(data), "evidence/" + H(data)[7:], len(data)
    c.files = {k: v for k, v in c.files.items() if k not in (H(POLICY_DOC)[7:] if vid == "TV-POL-01" else H(MODEL_CARD)[7:])}
    c.files[H(data)[7:]] = data
    pkg = build_package(c, vid)
    v = Vector(vid, f"Supplied {what} does not match the hash the decision cites", ["C-PRV-2"], "MC-4",
               f"Start from the TV-PKG-01 case. {cls} cites the {what} by artifactId and hash. Replace the supplied {what} "
               f"artifact with a different document (correct contentHash for the new bytes). The element still cites the original hash.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "PASS", "P-4": "MISMATCH"}, "claims": {"C-PRV-2": "MISMATCH"},
                  "failureCodes": ["ADEP-PRV-001"], "failingObject": c.element(cls)[1]["evidenceId"]}
    return v


def v_can01():
    c = base_case()
    pkg = build_package(c, "TV-CAN-01")
    text = package_json_bytes(pkg).decode()
    marker = '  "issuer": "Northwind Test Health Plan (synthetic)",\n'
    assert text.count(marker) == 1
    text = text.replace(marker, marker + '  "issuer": "Someone Else (synthetic)",\n')
    v = Vector("TV-CAN-01", "Duplicate JSON member name", ["C-INT-1"], "MC-2",
               "Take the TV-PKG-01 package.json text and insert a second \"issuer\" member with a different value, "
               "immediately after the first. Hashes and signatures are not recomputed; a parser that keeps either value "
               "would compute a different package hash from one that keeps the other.")
    v.inputs["package.adep.zip"] = (pkg, c.files, text.encode())
    v.expected = {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-STR-001"],
                  "note": "Reject at parse time. A verification result is still produced (WI-6 §9 item 7)."}
    return v


def v_can02():
    c = base_case()
    ev, el = c.element("PA-EC-04")
    el["value"] = {**el["value"], "claimLineAmountCents": 9007199254740993}
    salt = drv("salt/base/PA-EC-04")
    # The producer serialized the number as written; RFC 8785 cannot canonicalize it (outside the I-JSON range).
    committed = b'{"evidenceType":"ai_model_input","value":{"claimLineAmountCents":9007199254740993,"features":{"conservativeTherapyWeeks":6,"painWeeks":8,"redFlags":false}}}'
    el["commitment"] = commitment(salt, None, committed_bytes=committed)
    ev["elements"].sort(key=lambda e: e["evidenceId"])
    c.relink()
    v = Vector("TV-CAN-02", "Committed bytes cannot be in RFC 8785 canonical form", ["C-INT-1"], "MC-2",
               "Start from the TV-PKG-01 case. Add the integer 9007199254740993 (2^53 + 1) to the PA-EC-04 value. "
               "RFC 8785 cannot canonicalize it (I-JSON range), so the producer committed to its own serialization instead. "
               "Every later hash and signature is valid over that non-canonical commitment.")
    # build_package canonicalizes the whole package for its hash, which fails on this value; hash the producer's way
    pkg = build_package_noncanonical(c, "TV-CAN-02")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-STR-003"], "failingObject": el["evidenceId"],
                  "note": "The verifier must reject the value rather than round it. A verifier that rounds to 2^53 would compute a different commitment."}
    return v


def build_package_noncanonical(c, label):
    """Package hash over a serialization that keeps the out-of-range integer as written."""
    global jcs
    real = jcs
    def tolerant(obj):
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    jcs = tolerant
    try:
        return build_package(c, label)
    finally:
        jcs = real


def v_can03():
    out = {}
    for form in ("NFC", "NFD"):
        c = base_case(label="can03-" + form)
        ev, el = c.element("PA-EC-10")
        el["value"] = {"text": unicodedata.normalize(form, "Approved under MP-ORTHO-114 v7 criterion 1. Reviewed by René Côté.")}
        el["commitment"] = commitment(drv(f"salt/can03-{form}/PA-EC-10"), el["evidenceType"], value=el["value"])
        c.relink()
        out[form] = (c, build_package(c, "TV-CAN-03-" + form), el)
    v = Vector("TV-CAN-03", "Same text in NFC and in NFD", ["C-INT-1"], "MC-2",
               "Two valid packages. In each, PA-EC-10 contains the name 'René Côté': in package-nfc in Unicode NFC, in "
               "package-nfd in NFD. Both use the same salt derivation label scheme but different chains. Both must verify. "
               "The committed bytes differ, and each verifier must reproduce the published commitment exactly, with no normalization.")
    exp = {}
    for form, (c, pkg, el) in out.items():
        v.inputs[f"package-{form.lower()}.adep.zip"] = (pkg, c.files, None)
        exp[form] = {"evidenceId": el["evidenceId"], "commitment": el["commitment"],
                     "committedBytesSha256": H(jcs({"evidenceType": el["evidenceType"], "value": el["value"]}))}
    v.expected = {"properties": {"P-1": "PASS"}, "failureCodes": [], "commitments": exp,
                  "note": "Both packages PASS. The two commitments must differ, and each must equal the value given here."}
    return v


def v_rec01():
    c = base_case(label="rec01", ai_rationale="Recommendation generated by model; criteria 1 and 3 considered; "
                                              "no red-flag symptoms found in the submitted note.")
    pkg = build_package(c, "TV-REC-01")
    ev, el = c.element("PA-EC-06")
    v = Vector("TV-REC-01", "AI rationale event names its recording component", ["C-PRV-1"], "MC-4",
               "A valid case whose seq 2 event (ai.recommendation) has sourceType 'ai_component' and recordedBy "
               "'um-recommender 3.2.0 (synthetic)', and whose PA-EC-06 value carries a rationale text.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-4": "RESOLVED"}, "claims": {"C-PRV-1": "RESOLVED"}, "failureCodes": [],
                  "reconstruction": {"evidenceId": el["evidenceId"],
                                     "label": "as recorded by component um-recommender 3.2.0 (synthetic)",
                                     "rule": "A reconstruction presents the rationale as recorded by the named component, never as a finding of fact."}}
    return v


def v_rec02():
    private_case = Case("rec02", normal_flow(with_review=False),
                        expected_classes=[f"PA-EC-{i:02d}" for i in range(1, 12)])
    private_pkg = build_package(private_case, "TV-REC-02-private", completeness=False)
    c = copy.deepcopy(private_case)
    ev, el = c.element("PA-EC-02")
    for k in ("salt", "contentHash", "mediaType", "artifactReference"):
        el.pop(k, None)
    el["state"] = "redacted"
    c.files.pop(H(CLINICAL_NOTE)[7:], None)
    pkg = build_package(c, "TV-REC-02", completeness=False,
                        disclosure={"class": "redacted", "disclosureProfile": "REG",
                                    "linkedPackageHash": private_pkg["integrity"]["packageHash"]})
    v = Vector("TV-REC-02", "One redacted element and two expected classes never captured", ["C-CMP-2"], "MC-6, MC-8",
               "A case recorded without the review events, so PA-EC-07 and PA-EC-08 were never captured although the scope "
               "expects PA-EC-01 to PA-EC-11. The package is then disclosed under the REG profile with PA-EC-02 redacted "
               "(commitment kept; salt, content hash and file removed). The chain was recorded this way, so it is intact.")
    v.inputs["package.adep.zip"] = (pkg, c.files, None)
    v.expected = {"properties": {"P-1": "PASS", "P-5": "INCOMPLETE"}, "claims": {"C-CMP-2": "INCOMPLETE"},
                  "elementStates": {"PA-EC-02": "redacted", "PA-EC-07": "expected_not_captured", "PA-EC-08": "expected_not_captured"},
                  "failureCodes": ["ADEP-CMP-001"],
                  "reconstruction": {"rule": "PA-EC-02, PA-EC-07 and PA-EC-08 are shown as gaps; nothing inferred fills them."}}
    return v


def all_vectors():
    v, _, _ = v_pkg01()
    return [v, v_int01(), v_int02(), v_int03(), v_sig01(), v_sig03(), v_omi02(), v_pol("TV-POL-01"), v_pol("TV-POL-02"),
            v_can01(), v_can02(), v_can03(), v_rec01(), v_rec02()]


# ---------------------------------------------------------------- output
def write_vector(root, v):
    d = os.path.join(root, v.vid)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "input"))
    os.makedirs(os.path.join(d, "view"))
    with open(os.path.join(d, "input", "trust-anchors.json"), "w") as f:
        json.dump({"trustAnchors": TRUST_ANCHORS, "milestone": "M2"}, f, indent=2)
        f.write("\n")
    for name, (pkg, files, raw) in v.inputs.items():
        write_container(os.path.join(d, "input", name), pkg, files, package_json=raw)
        with open(os.path.join(d, "view", name.replace(".adep.zip", ".package.json")), "wb") as f:
            f.write(raw if raw is not None else package_json_bytes(pkg))
    exp = {"vector": v.vid, "catalog": "vectors/CATALOG.md", "generator": GEN_VERSION, "milestone": "M2",
           "claims": v.claims, "minimum": v.minimum, "trustAnchors": "input/trust-anchors.json",
           "otherProperties": OTHERS_RULE, **v.expected}
    with open(os.path.join(d, "expected.json"), "w") as f:
        json.dump(exp, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(d, "README.md"), "w") as f:
        f.write(f"# {v.vid}: {v.title}\n\n"
                f"- **Claims:** {', '.join(v.claims)}\n- **Minimum:** {v.minimum}\n- **Milestone:** M2\n\n"
                f"## Construction\n\n{v.construction}\n\n"
                f"## Files\n\n- `input/`: what a verifier receives. The package container(s) and the trust anchors for the run.\n"
                f"- `view/`: the package.json from each container, for reading only. Not an input.\n"
                f"- `expected.json`: expected property results and failure codes.\n\n"
                f"Generated by `tools/generate-vectors/generate.py` {GEN_VERSION}. Test keys only.\n")


def write_keys(root):
    d = os.path.join(root, "keys")
    os.makedirs(d, exist_ok=True)
    for k in (DEPLOYER, WITNESS, SEALER, OUTSIDER):
        with open(os.path.join(d, k.label + ".private.jwk.json"), "w") as f:
            json.dump(k.jwk_private(), f, indent=2)
            f.write("\n")
        with open(os.path.join(d, k.label + ".registration.json"), "w") as f:
            json.dump(k.registration(), f, indent=2)
            f.write("\n")
    with open(os.path.join(d, "trust-anchors.json"), "w") as f:
        json.dump({"trustAnchors": TRUST_ANCHORS,
                   "note": "TEST KEYS ONLY. outsider is deliberately not an anchor (TV-TRS-01)."}, f, indent=2)
        f.write("\n")
    with open(os.path.join(d, "README.md"), "w") as f:
        f.write("# Test keys\n\nThese keys sign the Open ADEP test vectors. Their private halves are published on purpose so that "
                "anyone can regenerate the vectors. **Never trust them outside this suite.** They are derived from the seed in "
                "`tools/generate-vectors/generate.py`.\n\n| Key | Role | Signature types | keyId |\n|---|---|---|---|\n" +
                "".join(f"| {k.label} | {k.role} | {', '.join(k.types)} | `{k.key_id}` |\n" for k in (DEPLOYER, WITNESS, SEALER, OUTSIDER)))


def main(repo):
    root = os.path.join(repo, "vectors")
    write_keys(root)
    vs = all_vectors()
    for v in vs:
        write_vector(root, v)
    print(f"wrote {len(vs)} vectors")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
