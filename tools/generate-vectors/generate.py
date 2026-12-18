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
GEN_VERSION = "0.3.0-rc.1"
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


def normal_flow(policy_hash=None, model_card_hash=None, with_review=True, ai_rationale=None, outcome="approve", urgent=False):
    """Basic PA case, normal flow (WI-5 §3, §4). Returns a list of event specs."""
    policy_hash = policy_hash or H(POLICY_DOC)
    model_card_hash = model_card_hash or H(MODEL_CARD)
    ev = [
        ("pa.request.received", "intake_system", "um-intake 5.1 (synthetic)", 0, [
            ("PA-EC-01", "x12_278_request", {"requestId": "PA-SYN-0001", "service": "72148 MRI lumbar spine",
                                             "requestingProvider": "NPI-SYNTHETIC-1", "member": "SYNTHETIC-0001",
                                             **({"urgency": "urgent", "decisionDueWithinHours": 72} if urgent else {})}, None),
            ("PA-EC-02", "clinical_note", None, ("application/pdf", CLINICAL_NOTE))]),
        ("policy.applied", "policy_engine", "criteria-engine 2.4 (synthetic)", 5, [
            ("PA-EC-03", "coverage_policy_reference", {"policyId": "MP-ORTHO-114", "version": "7",
                                                       "artifactId": "policy-MP-ORTHO-114-v7", "policyDocumentHash": policy_hash}, None)]),
        ("ai.recommendation", "ai_component", "um-recommender 3.2.0 (synthetic)", 9, [
            ("PA-EC-04", "ai_model_input", {"features": {"painWeeks": 8, "conservativeTherapyWeeks": 6, "redFlags": False}}, None),
            ("PA-EC-05", "ai_model_identification", {"modelId": "um-recommender", "version": "3.2.0",
                                                     "artifactId": "modelcard-um-recommender-3.2.0", "modelCardHash": model_card_hash}, None),
            ("PA-EC-06", "ai_model_output", {"recommendation": outcome, "confidence": "0.91" if outcome == "approve" else "0.78",
                                             "rationale": ai_rationale or "Criteria 1 met: pain > 6 weeks despite conservative therapy."}, None)]),
    ]
    if with_review:
        ev += [
            ("review.assigned", "workflow_system", "um-workqueue 4.0 (synthetic)", 15, [
                ("PA-EC-07", "reviewer_assignment", {"reviewerRole": "nurse_reviewer", "reviewer": "REVIEWER-SYN-7"}, None)]),
            ("review.action", "human_reviewer", "REVIEWER-SYN-7", 32, [
                ("PA-EC-08", "review_action", {"action": "accept", "note": "Agree with recommendation." if outcome == "approve" else
                                               "Physician review: criteria not met; denial upheld."}, None)]),
        ]
    ev += [
        ("determination.issued", "um_system", "um-core 9.3 (synthetic)", 40, [
            ("PA-EC-09", "final_determination", {"determination": "approve", "authorizationNumber": "AUTH-SYN-0001"}
             if outcome == "approve" else {"determination": "deny"}, None),
            ("PA-EC-10", "determination_rationale", {"text": "Approved under MP-ORTHO-114 v7 criterion 1."} if outcome == "approve"
             else {"text": "Denied: conservative therapy of 6 weeks not documented (MP-ORTHO-114 v7 criterion 1)."}, None)]),
        ("notification.sent", "correspondence_system", "notify 2.0 (synthetic)", 45, [
            ("PA-EC-11", "requestor_notification", {"channel": "portal", "recipient": "NPI-SYNTHETIC-1"}, None)]),
    ]
    if outcome == "deny":
        ev.append(("adverse.notice.sent", "correspondence_system", "notify 2.0 (synthetic)", 45, [
            ("PA-EC-13", "adverse_determination_notice", {"noticeId": "ABD-SYN-0003", "appealRightsIncluded": True,
                                                          "recipient": "SYNTHETIC-0001"}, None)]))
    ev.append(("chain.seal", "um_system", "um-core 9.3 (synthetic)", 46, []))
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
        self.extra_elements = [] # manifest entries listed by no event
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
        for el in self.extra_elements:
            if el["evidenceClass"] == cls:
                return None, el
        raise KeyError(cls)

    def reroot(self, ev):
        ev["elements"].sort(key=lambda e: e["evidenceId"])
        ev["header"]["evidenceIds"] = [e["evidenceId"] for e in ev["elements"]]
        ev["header"]["commitmentRoot"] = commitment_root([e["commitment"] for e in ev["elements"] if "commitment" in e])

    def relink(self, resign=True, reroot=True):
        """Recompute roots, hash links and both event signatures, in chain order."""
        prev = None
        for i, ev in enumerate(self.events):
            ev["header"]["seq"] = i
            ev["header"]["prevEventHash"] = prev
            if reroot:
                self.reroot(ev)
            prev = event_hash(ev["header"])
            if resign:
                self.sign_event(ev)

    def sign_event(self, ev, keys=("deployer", "witness"), record_key=None):
        target = {"kind": "event", "id": ev["header"]["eventId"], "hash": event_hash(ev["header"])}
        sigs = []
        if "deployer" in keys:
            sigs.append(make_signature(record_key or DEPLOYER, "evidence-record", target, f"{self.label}/{target['id']}/deployer"))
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


def build_package(case, label, seal=True, disclosure=None, completeness=True, extra=None, keys=None, report=None):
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
        "evidenceManifest": [el for ev in case.events for el in ev["elements"]] + case.extra_elements,
        "artifacts": case.artifacts,
        "signatures": [s for ev in case.events for s in ev["signatures"]],
        "keyRegistrations": [k.registration() for k in (keys or (DEPLOYER, WITNESS, SEALER))],
        "emergencyException": False,
        "disclosure": disclosure or {"class": "private"},
        "integrity": {"hashAlgorithm": "SHA-256", "canonicalization": "RFC8785", "packageHash": None},
    }
    if report is not None:
        pkg["completenessReport"] = report
    elif completeness:
        present = sorted({el["evidenceClass"] for el in pkg["evidenceManifest"]
                          if el["state"] == "present" and el["evidenceClass"] in case.expected_classes})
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


def _deflate_fixed(data):
    """Deterministic raw DEFLATE (RFC 1951): one final fixed-Huffman block, greedy LZ77.

    zlib's output differs between builds (zlib, zlib-ng, Windows vs Linux Python), so the
    vectors never use it to compress: this pure-Python encoder gives identical bytes everywhere.
    Any conforming inflater decodes it."""
    out, acc, nbits = bytearray(), 0, 0

    def put(value, n):                       # LSB-first bit packing
        nonlocal acc, nbits
        acc |= value << nbits
        nbits += n
        while nbits >= 8:
            out.append(acc & 0xFF); acc >>= 8; nbits -= 8

    def huff(code, n):                       # Huffman codes go MSB-first
        put(int(format(code, f"0{n}b")[::-1], 2), n)

    def lit(sym):
        if sym < 144: huff(0x30 + sym, 8)
        elif sym < 256: huff(0x190 + sym - 144, 9)
        elif sym < 280: huff(sym - 256, 7)
        else: huff(0xC0 + sym - 280, 8)

    lbase = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258]
    lext = [0] * 8 + [1] * 4 + [2] * 4 + [3] * 4 + [4] * 4 + [5] * 4 + [0]
    dbase = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073,
             4097, 6145, 8193, 12289, 16385, 24577]
    dext = [0, 0, 0, 0] + [i // 2 for i in range(2, 28)]

    put(1, 1); put(1, 2)                     # BFINAL=1, BTYPE=01 (fixed Huffman)
    heads, i, n = {}, 0, len(data)
    while i < n:
        best_len, best_dist = 0, 0
        if i + 3 <= n:
            for j in reversed(heads.get(data[i:i + 3], [])):     # nearest candidate first
                if i - j > 32768:
                    break
                k = 3
                while k < 258 and i + k < n and data[j + k] == data[i + k]:
                    k += 1
                if k > best_len:
                    best_len, best_dist = k, i - j
                    if k == 258:
                        break
        step = best_len if best_len >= 3 else 1
        for p in range(i, min(i + step, n - 2)):
            heads.setdefault(data[p:p + 3], []).append(p)
        if best_len >= 3:
            c = max(x for x in range(29) if lbase[x] <= best_len)
            lit(257 + c); put(best_len - lbase[c], lext[c])
            d = max(x for x in range(30) if dbase[x] <= best_dist)
            huff(d, 5); put(best_dist - dbase[d], dext[d])
        else:
            lit(data[i])
        i += step
    lit(256)                                 # end of block
    if nbits:
        out.append(acc & 0xFF)
    return bytes(out)


class _FixedDeflateCompressor:
    """Stands in for zlib's compressobj inside zipfile: buffers the entry, emits _deflate_fixed()."""
    def __init__(self):
        self.buf = bytearray()

    def compress(self, data):
        self.buf += data
        return b""

    def flush(self):
        return _deflate_fixed(bytes(self.buf))


def write_container(path, pkg, files, package_json=None, extra_files=None, compression=zipfile.ZIP_STORED,
                    reverse=False, date=(1980, 1, 1, 0, 0, 0)):
    """WI-6 §7. Deterministic ZIP: fixed dates, sorted names (stored entries unless told otherwise)."""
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
    original = zipfile._get_compressor
    if compression == zipfile.ZIP_DEFLATED:   # never let the platform's zlib choose the bytes
        zipfile._get_compressor = lambda *a, **k: _FixedDeflateCompressor()
    try:
        with zipfile.ZipFile(buf, "w", compression) as z:
            for name in sorted(entries, reverse=reverse):
                zi = zipfile.ZipInfo(name, date_time=date)
                zi.external_attr = 0o644 << 16
                zi.create_system = 3
                zi.compress_type = compression
                z.writestr(zi, entries[name])
    finally:
        zipfile._get_compressor = original
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:   # the container must decode to exactly what went in
        if sorted(z.namelist()) != sorted(entries) or any(z.read(k) != v for k, v in entries.items()):
            sys.exit(f"container check failed for {path}")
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


# ---------------------------------------------------------------- v0.3 M2 vectors, batch 2
ALL11 = [f"PA-EC-{i:02d}" for i in range(1, 12)]
PROFILES = {
    "TEST-INT": {"profileId": "TEST-INT", "version": "1", "recipientRole": "internal compliance (test)",
                 "mandatory": ALL11, "permitted": ALL11 + ["PA-EC-13"],
                 "notes": "Test profile for the vector suite. Not a published disclosure profile."},
    "TEST-APL": {"profileId": "TEST-APL", "version": "1", "recipientRole": "provider in an appeal (test)",
                 "mandatory": ["PA-EC-01", "PA-EC-03", "PA-EC-09", "PA-EC-10", "PA-EC-11"],
                 "permitted": ["PA-EC-02", "PA-EC-05", "PA-EC-06", "PA-EC-07", "PA-EC-08", "PA-EC-13"],
                 "notes": "Test profile modelled on privacy model 7.2 APL; class lists pending counsel review. PA-EC-04 (model input) is not permitted."},
    "TEST-META": {"profileId": "TEST-META", "version": "1", "recipientRole": "public metadata view (test)",
                  "mandatory": [], "permitted": [], "notes": "Test profile: every element redacted; metadata only."},
}


def profile_file(pid):
    return {"disclosure/profile.json": (json.dumps(PROFILES[pid], indent=2) + "\n").encode()}


def report(case, present, gaps=(), exclusions=(), redactions=(), disposals=(), verdict="complete"):
    r = {"profileReference": "adep.profile.pa.basic.v0",
         "scopeCoverage": {"presentClasses": sorted(c for c in present if c in case.expected_classes),
                           "percentage": pct(len([c for c in present if c in case.expected_classes]), len(case.expected_classes))},
         "gapList": [dict(g) for g in gaps], "exclusionList": [dict(e) for e in exclusions],
         "redactionList": [dict(r_) for r_ in redactions], "disposalList": [dict(d) for d in disposals],
         "assessmentLimitations": "Cannot detect evidence that never reached a capture point (NG-2). Synthetic test case."}
    if verdict:
        r["completenessVerdict"] = verdict
    return r


def flow_without(flow, *event_types):
    return [e for e in flow if e[0] not in event_types]


def redact(el):
    for k in ("salt", "value", "contentHash", "mediaType", "artifactReference"):
        el.pop(k, None)
    el["state"] = "redacted"


def simple(vid, title, claims, minimum, construction, case, pkg, expected, **opts):
    v = Vector(vid, title, claims, minimum, construction)
    v.inputs["package.adep.zip"] = (pkg, case.files, None, opts) if opts else (pkg, case.files, None)
    v.expected = expected
    return v


def v_pkg02():
    c = Case("pkg02", normal_flow(urgent=True))
    scope = scope_declaration(c)
    scope["declaredCollectionScope"] = ("Urgent prior-authorization case PA-SYN-0001 (decision required within 72 hours) "
                                        "from request receipt to requestor notification (synthetic).")
    pkg = build_package(c, "TV-PKG-02", extra={"scopeDeclaration": scope, "decision": {
        "decisionId": "PA-SYN-0001", "decisionType": "prior-authorization-urgent",
        "decisionTimestamp": "2026-11-02T14:40:00Z", "outcome": "approve"}})
    return simple("TV-PKG-02", "Urgent-flow package (WI-5 §6.1), approved, sealed", ["C-INT-1", "C-AUT-1", "C-AUT-2", "C-CMP-1"],
                  "MC-1", "As TV-PKG-01, for an urgent request: PA-EC-01 carries urgency 'urgent' with a 72-hour decision bound, "
                  "the scope declaration notes the urgent path, and the decision type is prior-authorization-urgent. "
                  "All classes apply (WI-5 §6.1). Every expected class is present.",
                  c, pkg, {"properties": M2_PASS, "completenessVerdict": "complete", "failureCodes": []})


def v_pkg03():
    c = Case("pkg03", normal_flow(outcome="deny"))
    pkg = build_package(c, "TV-PKG-03", extra={"decision": {
        "decisionId": "PA-SYN-0003", "decisionType": "prior-authorization",
        "decisionTimestamp": "2026-11-02T14:40:00Z", "outcome": "deny"}})
    return simple("TV-PKG-03", "Denial-flow package with adverse determination notice, sealed",
                  ["C-INT-1", "C-AUT-1", "C-AUT-2", "C-CMP-1"], "MC-1",
                  "A denial: the AI recommends deny, a physician reviewer upholds it, the determination is deny, and an "
                  "adverse.notice.sent event carries PA-EC-13 at the same time as the requestor notification (allowed by the "
                  "PA-EC-11 / PA-EC-13 pair). The scope expects PA-EC-01 to PA-EC-11 and PA-EC-13; all are present.",
                  c, pkg, {"properties": M2_PASS, "completenessVerdict": "complete", "failureCodes": []})


def v_str(vid):
    c = base_case()
    pkg = build_package(c, vid)
    if vid == "TV-STR-01":
        del pkg["issuer"]; what = "Remove the required member issuer from package.json."
        title = "Required field missing"
    elif vid == "TV-STR-02":
        pkg["emergencyException"] = "false"; what = "Set emergencyException to the string \"false\" instead of the boolean false."
        title = "Field with the wrong type"
    else:
        pkg["evidenceManifest"] = {e["evidenceId"]: e for e in pkg["evidenceManifest"]}
        what = "Replace the evidenceManifest array with an object keyed by evidenceId."
        title = "Malformed structure"
    pkg = finalize(pkg, vid)
    return simple(vid, title, ["C-INT-1"], "MC-2",
                  f"Start from the TV-PKG-01 case. {what} The package hash and seal are recomputed, so the only defect is structural.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-STR-002"],
                           "note": "Schema validation fails; the verifier still produces a result with a finding."})


def v_ref01():
    c = base_case()
    ev = c.events[3]
    bogus = uuid4("ref01/bogus")
    ev["header"]["evidenceIds"] = sorted(ev["header"]["evidenceIds"] + [bogus])
    c.relink(reroot=False)
    pkg = build_package(c, "TV-REF-01")
    return simple("TV-REF-01", "Event cites an element that is not in the manifest", ["C-INT-1"], "MC-3",
                  "Start from the TV-PKG-01 case. Add a UUID that matches no manifest element to the evidenceIds of the seq 3 "
                  "event. The commitment root is not changed (the extra ID has no commitment); hashes, links and signatures from "
                  "that event on are recomputed, so they are valid.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-REF-001"], "failingObject": bogus})


def v_ref02():
    c = base_case()
    el = c._element("PA-EC-12", "appeal_receipt", {"appealId": "APL-SYN-0001"}, None)
    c.extra_elements.append(el)
    pkg = build_package(c, "TV-REF-02")
    return simple("TV-REF-02", "Manifest lists a captured element that no event commits", ["C-INT-1"], "MC-3",
                  "Start from the TV-PKG-01 case. Add a present PA-EC-12 element, with its own salt and commitment, to the manifest "
                  "only. No event lists it, so no signature covers it.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-REF-002"], "failingObject": el["evidenceId"]})


def v_ref03():
    c = base_case()
    ev = c.events[1]
    target = {"kind": "event", "id": ev["header"]["eventId"], "hash": event_hash(ev["header"])}
    s = make_signature(OUTSIDER, "evidence-record", target, "ref03/extra")
    ev["signatures"].append(s)
    pkg = build_package(c, "TV-REF-03")
    return simple("TV-REF-03", "Signature names a key the package does not register", ["C-AUT-1"], "MC-3",
                  "Start from the TV-PKG-01 case. Add a valid extra evidence-record signature to the seq 1 event, made with the "
                  "outsider test key. The package's keyRegistrations do not include that key.",
                  c, pkg, {"properties": {"P-2": "FAIL"}, "failureCodes": ["ADEP-REF-003"], "failingObject": s["signatureId"]})


def v_trs01():
    c = base_case()
    ev = c.events[5]
    c.sign_event(ev, record_key=OUTSIDER)
    pkg = build_package(c, "TV-TRS-01", keys=(DEPLOYER, WITNESS, SEALER, OUTSIDER))
    s = [x for x in ev["signatures"] if x["signatureType"] == "evidence-record"][0]
    return simple("TV-TRS-01", "Valid signature by a key outside the stated trust anchors", ["C-AUT-1", "C-TRS-2"], "MC-5",
                  "Start from the TV-PKG-01 case. Sign the seq 5 event's evidence record with the outsider test key instead of the "
                  "deployer key. The outsider key is registered in the package, so the signature verifies, but it is not in "
                  "input/trust-anchors.json.",
                  c, pkg, {"properties": {"P-2": "PASS", "P-3": "FAIL"}, "claims": {"C-AUT-1": "PASS", "C-TRS-2": "FAIL"},
                           "failureCodes": ["ADEP-TRS-001"], "failingObject": s["signatureId"]})


def notif_less(label, state=None):
    c = Case(label, flow_without(normal_flow(), "notification.sent"), expected_classes=ALL11)
    if state:
        c.extra_elements.append({"evidenceId": uuid4(f"{label}/element/PA-EC-11"), "evidenceClass": "PA-EC-11",
                                 "evidenceType": "requestor_notification", "state": state, "materialToDecision": True})
    return c


def v_cmp01():
    c = notif_less("cmp01", "unavailable")
    rep_ = report(c, ALL11[:10], gaps=[{"classId": "PA-EC-11", "state": "unavailable",
                                        "reason": "Correspondence system outage; notification log not retrievable."}],
                  verdict="incomplete_documented")
    pkg = build_package(c, "TV-CMP-01", report=rep_)
    return simple("TV-CMP-01", "Incomplete, and the gap is documented", ["C-CMP-1", "C-CMP-2"], "MC-6",
                  "A sealed case with no notification event. The manifest records PA-EC-11 in state unavailable (no commitment), "
                  "and the producer's report lists it on the gap list with a reason.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-5": "INCOMPLETE"}, "completenessVerdict": "incomplete_documented",
                           "elementStates": {"PA-EC-11": "unavailable"}, "failureCodes": ["ADEP-CMP-001"]})


def v_cmp02():
    c = notif_less("cmp02")
    pkg = build_package(c, "TV-CMP-02", completeness=False)
    return simple("TV-CMP-02", "Incomplete, and the gap is not documented", ["C-CMP-1"], "MC-6",
                  "A sealed case with no notification event. The scope expects PA-EC-11, but the manifest has no PA-EC-11 element "
                  "in any state and the producer supplies no completeness report.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-5": "INCOMPLETE"}, "completenessVerdict": "incomplete_undocumented",
                           "elementStates": {"PA-EC-11": "expected_not_captured"}, "failureCodes": ["ADEP-CMP-001"]})


def v_cmp03():
    exp = ["PA-EC-01", "PA-EC-02", "PA-EC-03", "PA-EC-04", "PA-EC-05", "PA-EC-06", "PA-EC-09", "PA-EC-10", "PA-EC-11"]
    c = Case("cmp03", normal_flow(with_review=False), expected_classes=exp)
    reason = "No human review: auto-approval within delegated authority (synthetic)."
    for cls, et in (("PA-EC-07", "reviewer_assignment"), ("PA-EC-08", "review_action")):
        c.extra_elements.append({"evidenceId": uuid4(f"cmp03/element/{cls}"), "evidenceClass": cls, "evidenceType": et,
                                 "state": "excluded", "materialToDecision": False})
    rep_ = report(c, exp, exclusions=[{"classId": "PA-EC-07", "reason": reason}, {"classId": "PA-EC-08", "reason": reason}])
    pkg = build_package(c, "TV-CMP-03", report=rep_)
    return simple("TV-CMP-03", "Classes excluded by the scope", ["C-CMP-2"], "MC-6",
                  "A case with no human review. The scope does not expect PA-EC-07 or PA-EC-08 (WI-5 §3.2: excluded when no review "
                  "occurred). The manifest records both as excluded with a reason, and the report lists them on the exclusion list.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-5": "COMPLETE"}, "completenessVerdict": "complete",
                           "elementStates": {"PA-EC-07": "excluded", "PA-EC-08": "excluded"}, "failureCodes": []})


def v_ord(vid):
    flow = normal_flow()
    if vid == "TV-ORD-01":
        i = [e[0] for e in flow].index("ai.recommendation")
        etype, src, rec, minute, elems = flow[i]
        flow[i:i + 1] = [("ai.input.prepared", src, rec, minute, elems[:2]), ("ai.recommendation", src, rec, minute - 1, elems[2:])]
        what = ("The AI input (PA-EC-04, PA-EC-05) and output (PA-EC-06) are recorded as two events in that order, but the output "
                "event's claimedTime (14:08) is one minute earlier than the input event's (14:09).")
        pair = ["PA-EC-04", "PA-EC-06"]
    else:
        i = [e[0] for e in flow].index("notification.sent")
        etype, src, rec, minute, elems = flow[i]
        flow[i] = (etype, src, rec, 38, elems)
        what = "The notification event (PA-EC-11) has claimedTime 14:38, earlier than the determination event (PA-EC-09) at 14:40."
        pair = ["PA-EC-09", "PA-EC-11"]
    c = Case(vid.lower(), flow)
    pkg = build_package(c, vid)
    return simple(vid, f"{pair[1]} timestamped earlier than {pair[0]}", ["C-TMP-1"], "MC-7",
                  f"A valid case. {what} Everything is correctly hashed and signed; only the claimed times are out of order.",
                  c, pkg, {"properties": M2_PASS, "orderingFindings": [pair], "failureCodes": ["ADEP-ORD-001"],
                           "note": "An ordering finding at M2. Both P-6 aspects stay NOT_EVALUATED; no other property changes."})


def v_ord03():
    c = base_case(label="ord03")
    del c.events[1]["header"]["timeSource"]
    c.relink()
    pkg = build_package(c, "TV-ORD-03")
    return simple("TV-ORD-03", "Timestamp with no named time source", ["C-TMP-1"], "MC-7",
                  "A valid case whose seq 1 event (policy.applied) has a claimedTime but no timeSource member. Hashes and "
                  "signatures are computed over the header as it is.",
                  c, pkg, {"properties": M2_PASS, "failureCodes": ["ADEP-ORD-002"], "failingObject": c.events[1]["header"]["eventId"],
                           "note": "A finding at M2 (WI-4 SEC-TEMP-1). Both P-6 aspects stay NOT_EVALUATED."})


def dsc_private(label):
    c = Case(label, normal_flow())
    return c, build_package(c, label + "-private", disclosure={"class": "private", "disclosureProfile": "TEST-INT"})


def v_dsc01():
    c, pkg = dsc_private("dsc01")
    pkg = finalize(pkg, "TV-DSC-01")
    return simple("TV-DSC-01", "Full disclosure", ["C-INT-1", "C-CMP-1"], "MC-8",
                  "A valid private package disclosed under the TEST-INT profile, which permits every class. Every element is "
                  "present with its salt and content. The container carries disclosure/profile.json.",
                  c, pkg, {"properties": M2_PASS, "completenessVerdict": "complete", "failureCodes": []},
                  extra_files=profile_file("TEST-INT"))


def redacted_pkg(label, classes, profile, cls_="redacted", producer_report=None, alter=None):
    c, private = dsc_private(label)
    rc = copy.deepcopy(c)
    for cls in classes:
        _, el = rc.element(cls)
        if "artifactReference" in el:
            rc.files.pop(el["artifactReference"].split("/", 1)[1], None)
        redact(el)
    if alter:
        alter(rc)
    present = [e["evidenceClass"] for ev in rc.events for e in ev["elements"] if e["state"] == "present"]
    rep_ = producer_report(rc, present) if producer_report else report(
        rc, present, redactions=[{"classId": x, "disclosureProfileReference": profile} for x in classes])
    pkg = build_package(rc, label, report=rep_, disclosure={"class": cls_, "disclosureProfile": profile,
                                                            "linkedPackageHash": private["integrity"]["packageHash"]})
    return rc, pkg


def v_dsc02():
    c, pkg = redacted_pkg("TV-DSC-02", ["PA-EC-04"], "TEST-APL")
    return simple("TV-DSC-02", "Partial redaction", ["C-INT-1", "C-CMP-1", "C-CMP-2"], "MC-8, MC-9",
                  "A private package is disclosed under TEST-APL, which does not permit PA-EC-04 (AI model input). PA-EC-04 is "
                  "redacted: its commitment stays, its salt and value are removed. The package links to the private package hash.",
                  c, pkg, {"properties": M2_PASS, "completenessVerdict": "complete", "elementStates": {"PA-EC-04": "redacted"},
                           "failureCodes": [], "note": "The redacted commitment still verifies under the signed event root."},
                  extra_files=profile_file("TEST-APL"))


def v_dsc03():
    c, private = dsc_private("TV-DSC-03")
    rc = copy.deepcopy(c)
    for ev in rc.events:
        for el in ev["elements"]:
            redact(el)
    rc.files = {}
    rc.artifacts = []
    rep_ = report(rc, [], redactions=[{"classId": x, "disclosureProfileReference": "TEST-META"} for x in ALL11])
    pkg = build_package(rc, "TV-DSC-03", report=rep_, disclosure={"class": "public", "disclosureProfile": "TEST-META",
                                                                   "linkedPackageHash": private["integrity"]["packageHash"]})
    return simple("TV-DSC-03", "Full redaction: metadata only", ["C-INT-1", "C-CMP-1", "C-PRV-2"], "MC-8",
                  "The same private package disclosed under TEST-META: every element is redacted, and no files or artifacts are "
                  "included. Headers, commitments, signatures and the seal remain.",
                  rc, pkg, {"properties": {"P-1": "PASS", "P-2": "PASS", "P-3": "PASS", "P-5": "COMPLETE"},
                            "claims": {"C-PRV-2": "NOT_EVALUATED"}, "completenessVerdict": "complete",
                            "elementStates": {x: "redacted" for x in ALL11}, "failureCodes": [],
                            "note": "No policy or model reference can be read, so C-PRV-2's precondition is absent: NOT_EVALUATED, not MISMATCH."},
                  extra_files=profile_file("TEST-META"))


def v_dsc04():
    def wrong(rc, present):
        return report(rc, present, gaps=[{"classId": "PA-EC-04", "state": "expected_not_captured"}], verdict="incomplete_documented")
    c, pkg = redacted_pkg("TV-DSC-04", ["PA-EC-04"], "TEST-APL", producer_report=wrong)
    return simple("TV-DSC-04", "Redacted element reported as expected_not_captured", ["C-CMP-2"], "MC-8",
                  "As TV-DSC-02, but the producer's completeness report puts the redacted PA-EC-04 on the gap list as "
                  "expected_not_captured and claims incomplete_documented.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-5": "COMPLETE"}, "completenessVerdict": "complete",
                           "elementStates": {"PA-EC-04": "redacted"}, "failureCodes": ["ADEP-CMP-003"],
                           "note": "The producer's report breaks C-CMP-2's rule that redacted is not reported as expected_not_captured. "
                                   "The verifier derives P-5 from the manifest states, which is COMPLETE, and reports the misstatement."},
                  extra_files=profile_file("TEST-APL"))


def reexport_bytes(pkg):
    """A different but equivalent serialization: keys reversed, 4-space indent, ASCII escapes."""
    def rev(o):
        if isinstance(o, dict):
            return {k: rev(o[k]) for k in sorted(o, reverse=True)}
        if isinstance(o, list):
            return [rev(x) for x in o]
        return o
    return (json.dumps(rev(pkg), indent=4, ensure_ascii=True) + "\n").encode()


def v_exp(vid):
    if vid == "TV-EXP-01":
        c = Case("exp01", normal_flow()); pkg = build_package(c, vid); extra = {}; what = "a complete package"
        exp = {"properties": M2_PASS, "completenessVerdict": "complete"}
    else:
        c, pkg = redacted_pkg(vid, ["PA-EC-04"], "TEST-APL"); extra = profile_file("TEST-APL"); what = "the TV-DSC-02-style redacted package"
        exp = {"properties": M2_PASS, "completenessVerdict": "complete", "elementStates": {"PA-EC-04": "redacted"}}
    v = Vector(vid, f"Export, re-import and re-verify {what}", ["C-INT-1", "C-AUT-1"], "MC-10",
               f"Two containers hold {what}. exported.adep.zip is as produced. reimported.adep.zip is what another system wrote "
               "back after importing it: package.json re-serialized (members in reverse order, 4-space indent, non-ASCII escaped), "
               "entries DEFLATE-compressed, written in reverse order with different dates. No value changed.")
    v.inputs["exported.adep.zip"] = (pkg, c.files, None, {"extra_files": extra})
    v.inputs["reimported.adep.zip"] = (pkg, c.files, reexport_bytes(pkg), {"extra_files": extra, "compression": zipfile.ZIP_DEFLATED,
                                                                            "reverse": True, "date": (2026, 12, 1, 9, 30, 0)})
    v.expected = {**exp, "failureCodes": [], "sameResultForAllInputs": True, "packageHash": pkg["integrity"]["packageHash"],
                  "note": "Both containers must give identical property results and the same recomputed package hash."}
    return v


def v_rec03():
    c = base_case(label="rec03")
    c.events[4]["header"]["sourceType"] = ""
    c.relink()
    pkg = build_package(c, "TV-REC-03")
    return simple("TV-REC-03", "Event with a blank source type", ["C-PRV-1"], "C-PRV-1 gap",
                  "A valid case whose seq 4 event (review.action) has sourceType set to the empty string. Hashes and signatures "
                  "are computed over the header as it is.",
                  c, pkg, {"properties": {"P-4": "UNRESOLVED"}, "claims": {"C-PRV-1": "UNRESOLVED"},
                           "failureCodes": ["ADEP-PRV-002"], "failingObject": c.events[4]["header"]["eventId"]})


def v_omi01():
    c = base_case()
    removed = c.events.pop(3)
    pkg = build_package(c, "TV-OMI-01", completeness=False)
    return simple("TV-OMI-01", "Mid-chain event removed", ["C-INT-1", "C-CMP-1"], "MC-4",
                  "Start from the TV-PKG-01 case and delete the seq 3 event (review.assigned) and its PA-EC-07 element. Nothing is "
                  "re-linked: the next event keeps seq 4 and a prevEventHash pointing at the deleted event. The package hash and "
                  "seal are recomputed.",
                  c, pkg, {"properties": {"P-1": "FAIL", "P-5": "INCOMPLETE"}, "failureCodes": ["ADEP-INT-002", "ADEP-INT-003", "ADEP-CMP-001"],
                           "elementStates": {"PA-EC-07": "expected_not_captured"}, "failingObject": removed["header"]["eventId"],
                           "note": "P-5 is also INCOMPLETE because the removed event carried the only PA-EC-07 element."})


def v_prv01():
    c = base_case(label="prv01")
    _, a = c.element("PA-EC-09")
    _, b = c.element("PA-EC-10")
    salt = ub64(a["salt"])
    b["salt"] = a["salt"]
    b["commitment"] = commitment(salt, b["evidenceType"], value=b["value"])
    c.relink()
    pkg = build_package(c, "TV-PRV-01")
    return simple("TV-PRV-01", "Two elements share a salt", ["C-INT-1"], "MC-2",
                  "A case in which PA-EC-10 reuses PA-EC-09's salt. Both commitments are correctly computed with that salt, and "
                  "every root, link and signature is valid.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-007"], "failingObject": b["evidenceId"],
                           "note": "WI-6 §4.6 item 2: salts must be unique within a package."})


def v_prv05():
    def alter(rc):
        _, el = rc.element("PA-EC-04")
        h = el["commitment"]
        el["commitment"] = h[:-1] + ("0" if h[-1] != "0" else "1")
    c, pkg = redacted_pkg("TV-PRV-05", ["PA-EC-04"], "TEST-APL", alter=alter)
    return simple("TV-PRV-05", "Redacted element with an altered commitment", ["C-INT-1"], "MC-8",
                  "As TV-DSC-02, then change the last hex digit of the redacted PA-EC-04 commitment. The event root, links and "
                  "signatures are not recomputed. The package hash and seal are.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-001"],
                           "failingObject": c.element("PA-EC-04")[1]["evidenceId"]},
                  extra_files=profile_file("TEST-APL"))


def v_prv06():
    c = Case("prv06", normal_flow())
    _, el = c.element("PA-EC-02")
    c.files.pop(el["artifactReference"].split("/", 1)[1], None)
    for k in ("salt", "contentHash", "mediaType", "artifactReference"):
        el.pop(k, None)
    el["state"] = "disposed"
    present = [x for x in ALL11 if x != "PA-EC-02"]
    rep_ = report(c, present, disposals=[{"classId": "PA-EC-02", "disposalPolicyReference":
                                          "Retention policy RP-7 (synthetic): content key destroyed (crypto-shredding)."}], verdict=None)
    pkg = build_package(c, "TV-PRV-06", report=rep_)
    return simple("TV-PRV-06", "Crypto-shredded element", ["C-INT-1", "C-CMP-2"], "MC-6",
                  "A valid sealed case in which PA-EC-02's content key was destroyed under a retention policy. The element is in "
                  "state disposed (decision N-5): its commitment stays, its salt, content hash and file are gone. The report lists "
                  "it on the disposal list.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-2": "PASS", "P-3": "PASS"}, "elementStates": {"PA-EC-02": "disposed"},
                           "unassertedProperties": ["P-5"], "failureCodes": [],
                           "note": "An expected class in disposed matches none of the four verdicts (WI-2 §4.3, OI-7), so neither P-5 "
                                   "nor the verdict is asserted. The report omits the verdict, as its schema allows."})


def batch2():
    return [v_pkg02(), v_pkg03(), v_str("TV-STR-01"), v_str("TV-STR-02"), v_str("TV-STR-03"), v_ref01(), v_ref02(), v_ref03(),
            v_trs01(), v_cmp01(), v_cmp02(), v_cmp03(), v_ord("TV-ORD-01"), v_ord("TV-ORD-02"), v_ord03(),
            v_dsc01(), v_dsc02(), v_dsc03(), v_dsc04(), v_exp("TV-EXP-01"), v_exp("TV-EXP-02"), v_rec03(), v_omi01(),
            v_prv01(), v_prv05(), v_prv06()]


def ub64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))



# ---------------------------------------------------------------- v0.3 vectors for the remaining Annex A codes
def v_str04():
    c = base_case(label="str04")
    pkg = build_package(c, "TV-STR-04")
    return simple("TV-STR-04", "Container entry with an unsafe name", ["C-INT-1"], "MC-2",
                  "A valid case whose container also holds an entry named ../outside.txt. Everything inside package.json is "
                  "valid; only the container breaks WI-6 §7 rule 1.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-STR-004"], "failingObject": "../outside.txt",
                           "note": "A verifier must refuse to extract or resolve the entry, and report it. It must never write outside its working area."},
                  extra_files={"../outside.txt": b"This entry must never be extracted.\n"})


def v_str05():
    c = base_case(label="str05")
    pkg = build_package(c, "TV-STR-05")
    pkg["packageVersion"] = "0.9"
    pkg = finalize(pkg, "TV-STR-05")
    return simple("TV-STR-05", "Unsupported package version", ["C-INT-1"], "MC-2",
                  "A valid case whose packageVersion is \"0.9\", a version that does not exist. The package hash and seal are "
                  "recomputed, so the version is the only defect.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-STR-005"],
                           "note": "Not 0.1 or 0.2, so not a legacy package (WI-6 §6). A verifier may also report ADEP-STR-002."})


def v_ref04():
    c = base_case(label="ref04")
    _, el = c.element("PA-EC-02")
    files = {k: v for k, v in c.files.items() if k != el["artifactReference"].split("/", 1)[1]}
    pkg = build_package(c, "TV-REF-04")
    v = simple("TV-REF-04", "Element names a file the container does not hold", ["C-INT-1"], "MC-3",
               "A valid case whose PA-EC-02 element (state present) names evidence/<hash> as its artifactReference, but the "
               "container has no such entry. package.json is unchanged and validly sealed.",
               c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-REF-004"], "failingObject": el["evidenceId"]})
    v.inputs["package.adep.zip"] = (pkg, files, None)
    return v


def v_int04():
    c = base_case(label="int04")
    pkg = build_package(c, "TV-INT-04")
    pkg["issuer"] = "Northwind Test Health Plan (synthetic, edited)"
    return simple("TV-INT-04", "Package hash does not match the package", ["C-INT-1"], "MC-4",
                  "A valid sealed case, then the issuer member is edited after sealing. integrity.packageHash and the seal are "
                  "left as they were, so the seal still verifies over the stated hash, but that hash no longer matches.",
                  c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-005"],
                           "note": "The seal signature itself verifies over the stated hash; the defect is the mismatch between the stated and the recomputed package hash."})


def v_int05():
    c = base_case(label="int05")
    _, el = c.element("PA-EC-02")
    hx = el["artifactReference"].split("/", 1)[1]
    data = bytearray(c.files[hx]); data[-2] ^= 0x01
    files = dict(c.files); files[hx] = bytes(data)
    pkg = build_package(c, "TV-INT-05")
    v = simple("TV-INT-05", "File bytes do not match their content hash", ["C-INT-1"], "MC-4",
               "A valid case, then one bit of the PA-EC-02 clinical-note file is flipped inside the container. The file keeps "
               "its name (the original hash), and package.json is unchanged and validly sealed.",
               c, pkg, {"properties": {"P-1": "FAIL"}, "failureCodes": ["ADEP-INT-006"], "failingObject": el["evidenceId"]})
    v.inputs["package.adep.zip"] = (pkg, files, None)
    return v


def v_sig04():
    c = base_case(label="sig04")
    ev = c.events[3]
    c.sign_event(ev, record_key=WITNESS)
    pkg = build_package(c, "TV-SIG-04")
    s = [x for x in ev["signatures"] if x["signatureType"] == "evidence-record"][0]
    return simple("TV-SIG-04", "Key used for a signature type its registration does not permit", ["C-AUT-1"], "MC-4, MC-5",
                  "A valid case whose seq 3 evidence record is signed with the witness key. That key is registered and trusted, and "
                  "the signature verifies, but its registration permits only continuity-counter-signature.",
                  c, pkg, {"properties": {"P-2": "FAIL"}, "failureCodes": ["ADEP-AUT-004"], "failingObject": s["signatureId"]})


def v_pol04():
    c = base_case(label="pol04")
    c.artifacts = [a for a in c.artifacts if a["artifactId"] != "policy-MP-ORTHO-114-v7"]
    c.files.pop(H(POLICY_DOC)[7:], None)
    pkg = build_package(c, "TV-POL-04")
    return simple("TV-POL-04", "Cited policy document is not supplied", ["C-PRV-2"], "MC-4",
                  "A valid case whose PA-EC-03 element cites the coverage policy by artifactId and hash, but the package supplies "
                  "no such artifact and the container holds no policy file.",
                  c, pkg, {"properties": {"P-1": "PASS", "P-4": "UNRESOLVED"}, "claims": {"C-PRV-2": "UNRESOLVED"},
                           "failureCodes": ["ADEP-PRV-003"], "failingObject": c.element("PA-EC-03")[1]["evidenceId"]})


def batch3():
    return [v_str04(), v_str05(), v_ref04(), v_int04(), v_int05(), v_sig04(), v_pol04()]

def all_vectors():
    v, _, _ = v_pkg01()
    return [v, v_int01(), v_int02(), v_int03(), v_sig01(), v_sig03(), v_omi02(), v_pol("TV-POL-01"), v_pol("TV-POL-02"),
            v_can01(), v_can02(), v_can03(), v_rec01(), v_rec02()] + batch2() + batch3()


# ---------------------------------------------------------------- output
def write_vector(root, v):
    d = os.path.join(root, v.vid)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "input"))
    os.makedirs(os.path.join(d, "view"))
    with open(os.path.join(d, "input", "trust-anchors.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"trustAnchors": TRUST_ANCHORS, "milestone": "M2"}, f, indent=2)
        f.write("\n")
    for name, inp in v.inputs.items():
        pkg, files, raw = inp[:3]
        opts = inp[3] if len(inp) > 3 else {}
        write_container(os.path.join(d, "input", name), pkg, files, package_json=raw, **opts)
        with open(os.path.join(d, "view", name.replace(".adep.zip", ".package.json")), "wb") as f:
            f.write(raw if raw is not None else package_json_bytes(pkg))
    exp = {"vector": v.vid, "catalog": "vectors/CATALOG.md", "generator": GEN_VERSION, "milestone": "M2",
           "claims": v.claims, "minimum": v.minimum, "trustAnchors": "input/trust-anchors.json",
           "otherProperties": OTHERS_RULE, **v.expected}
    with open(os.path.join(d, "expected.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(exp, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8", newline="\n") as f:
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
        with open(os.path.join(d, k.label + ".private.jwk.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(k.jwk_private(), f, indent=2)
            f.write("\n")
        with open(os.path.join(d, k.label + ".registration.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(k.registration(), f, indent=2)
            f.write("\n")
    with open(os.path.join(d, "trust-anchors.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"trustAnchors": TRUST_ANCHORS,
                   "note": "TEST KEYS ONLY. outsider is deliberately not an anchor (TV-TRS-01)."}, f, indent=2)
        f.write("\n")
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8", newline="\n") as f:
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
