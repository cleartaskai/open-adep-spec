# Tools

| Tool | What it does | What it does not do |
|---|---|---|
| `generate-vectors/generate.py` | Builds the test vectors in `vectors/` from `vectors/CATALOG.md` and WI-6. Deterministic: salts, identifiers and test keys come from a published seed, and ES256 signatures use RFC 6979 nonces, text is written as UTF-8 with LF, and ZIP entries are compressed by the generator's own DEFLATE encoder rather than the platform's zlib, so a re-run on any platform gives byte-identical files | Use adep-core or any verifier code (WI-1 Annex B independence) |
| `check-vectors/check_vectors.py` | Checks each vector's layout, opens its containers, rejects duplicate JSON members, and validates `package.json` against `schemas/` | Verify hashes or signatures. It has no verification logic |

Requirements: Python 3.10 or later, `rfc8785`, `cryptography` 43 or later, `jsonschema` 4.18 or later.

```
pip install rfc8785 "cryptography>=43" "jsonschema>=4.18"
python3 tools/generate-vectors/generate.py .
python3 tools/check-vectors/check_vectors.py .
```

The keys in `vectors/keys/` are test keys with published private halves. Never trust them outside this suite.
