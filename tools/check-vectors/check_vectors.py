#!/usr/bin/env python3
"""Structural check of the Open ADEP test-vector suite.

For each vectors/TV-*/ directory this checks the layout, opens every input container,
parses package.json (rejecting duplicate member names), validates it against
schemas/evidence-package.schema.json, and checks expected.json has the required keys.

It contains NO verification logic: it does not recompute hashes or check signatures.
A vector whose expected failure is structural (ADEP-STR-*) is expected to fail
parsing or schema validation here, and that is reported as "expected".

Usage: python3 check_vectors.py <repo-root>      exit status 0 when everything is as expected
Requires: jsonschema (>= 4.18), referencing.
"""
import glob, json, os, sys, zipfile
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

LAYOUT_REQUIRED = {"package.json", "integrity/canonicalization.txt", "integrity/package-hash.txt"}
LAYOUT_PREFIXES = ("evidence/", "integrity/", "disclosure/")
LAYOUT_FILES = {"package.json", "dbom.json"}
EXPECTED_KEYS = {"vector", "milestone", "claims", "properties", "failureCodes"}


class DuplicateKey(ValueError):
    pass


def no_dupes(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise DuplicateKey(k)
        seen[k] = v
    return seen


def load_schemas(repo):
    reg, by_id = Registry(), {}
    for p in sorted(glob.glob(os.path.join(repo, "schemas", "*.schema.json"))):
        s = json.load(open(p, encoding="utf-8"))
        Draft202012Validator.check_schema(s)
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        by_id[s["$id"]] = s
    return reg, by_id


def check_container(path, validator):
    problems = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            problems.append("STR: repeated entry names")
        for n in names:
            if n.startswith("/") or ".." in n.split("/"):
                problems.append(f"STR: unsafe entry name {n}")
            elif n not in LAYOUT_FILES and not n.startswith(LAYOUT_PREFIXES):
                problems.append(f"entry outside the WI-6 §7 layout: {n}")
        missing = LAYOUT_REQUIRED - set(names)
        if missing:
            problems.append(f"missing {sorted(missing)}")
            return problems, None
        raw = z.read("package.json").decode("utf-8")
    try:
        pkg = json.loads(raw, object_pairs_hook=no_dupes)
    except DuplicateKey as e:
        return problems + [f"STR: duplicate member name '{e}'"], None
    except ValueError as e:
        return problems + [f"STR: not JSON ({e})"], None
    for err in sorted(validator.iter_errors(pkg), key=lambda e: list(e.absolute_path)):
        loc = "/".join(str(x) for x in err.absolute_path) or "(root)"
        problems.append(f"STR: schema: {loc}: {err.message[:160]}")
    return problems, pkg


def main(repo):
    reg, by_id = load_schemas(repo)
    validator = Draft202012Validator(by_id["urn:open-adep:wi6:evidence-package"], registry=reg)
    failures = 0
    for d in sorted(glob.glob(os.path.join(repo, "vectors", "TV-*"))):
        vid = os.path.basename(d)
        try:
            exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"FAIL {vid}: expected.json unreadable ({e})"); failures += 1; continue
        issues = [f"expected.json missing {k}" for k in sorted(EXPECTED_KEYS - set(exp))]
        if exp.get("vector") != vid:
            issues.append("expected.json vector id does not match the directory")
        if not os.path.isfile(os.path.join(d, "README.md")):
            issues.append("README.md missing")
        structural = any(c.startswith("ADEP-STR-") for c in exp.get("failureCodes", []))
        zips = sorted(glob.glob(os.path.join(d, "input", "*.adep.zip")))
        if not zips:
            issues.append("no input container")
        notes = []
        for zp in zips:
            problems, _ = check_container(zp, validator)
            str_problems = [p for p in problems if p.startswith("STR:")]
            other = [p for p in problems if not p.startswith("STR:")]
            issues += [f"{os.path.basename(zp)}: {p}" for p in other]
            if str_problems and not structural:
                issues += [f"{os.path.basename(zp)}: {p}" for p in str_problems]
            elif str_problems:
                notes.append(f"{os.path.basename(zp)}: rejected as expected ({str_problems[0][5:]})")
        if issues:
            failures += 1
            print(f"FAIL {vid}"); [print("     " + i) for i in issues]
        else:
            print(f"ok   {vid}" + (f"  [{'; '.join(notes)}]" if notes else ""))
    print(f"\n{failures} vector(s) with problems")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
