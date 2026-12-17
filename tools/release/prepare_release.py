#!/usr/bin/env python3
"""Open ADEP tag-day preparation for v0.3.0.

Run on the release day, from the repository root, on an up-to-date `main`:

    python tools/release/prepare_release.py --date 2027-01-15            # dry run: checks only, changes nothing
    python tools/release/prepare_release.py --date 2027-01-15 --apply    # edits, commits, writes the manifest

What --apply does, in order:
  1. Pre-flight: on main, clean working tree, level with origin/main, tag not yet used.
  2. Checks: check-vectors passes; regenerated vectors are byte-identical to the committed ones.
  3. Archives the previous manifest and receipt under releases/<previous release>/.
  4. Switches status text from "release candidate" to "released" (exact, asserted replacements).
  5. Commits those edits ("Release v0.3.0: final status").
  6. Builds RELEASE_MANIFEST.json from the bytes git stores at HEAD (immune to CRLF conversion).
  7. Stamps it with OpenTimestamps if the `ots` client is installed.
  8. Commits the manifest (and receipt) ("Release v0.3.0: manifest").

It never pushes, tags or publishes. The printed next steps cover those (see TAG-DAY.md).

Requires: Python 3.10+, git, rfc8785, cryptography>=43, jsonschema>=4.18.
Optional: opentimestamps-client (`pip install opentimestamps-client`) for step 7.
"""
import argparse, datetime, hashlib, json, os, shutil, subprocess, sys, tempfile

RELEASE = "v0.3.0"
PREVIOUS = "v0.2.0-phase0"
PROJECT = "Open ADEP"
EXCLUDE_PREFIXES = ("releases/",)
EXCLUDE_FILES = {"RELEASE_MANIFEST.json", "RELEASE_MANIFEST.json.ots"}


def run(cmd, check=True, capture=True, **kw):
    r = subprocess.run(cmd, check=False, capture_output=capture, text=True, **kw)
    if check and r.returncode != 0:
        sys.exit(f"FAILED: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r


def git(*args, **kw):
    return run(["git", *args], **kw).stdout.strip()


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def status_edits(date):
    """Exact replacements from release-candidate wording to released wording. Each must match once."""
    ld = long_date(date)
    released = f"| Status | Normative. Released in Open ADEP v0.3.0 on {date} |"
    rc_status = "| Status | v0.3.0 release candidate. Normative when v0.3.0 is tagged, after independent review |"
    return {
        "spec/WI-6-wire-format/wire-format-v0-draft.md": [
            ("| Document | ADEP-WI6-WIRE-v0.3.0-rc.2 |", "| Document | ADEP-WI6-WIRE-v0.3.0 |"),
            (rc_status, released),
            ("| v0.3.0-rc.2 | 2026-12-17 | Independent review completed with no major issues; §9 points 4 to 7 confirmed; N-3 rights confirmed |",
             f"| v0.3.0-rc.2 | 2026-12-17 | Independent review completed with no major issues; §9 points 4 to 7 confirmed; N-3 rights confirmed |\n"
             f"| v0.3.0 | {date} | Released. No normative change from rc.2 |"),
        ],
        "spec/WI-6-wire-format/annex-a-failure-codes.md": [
            ("| Document | ADEP-WI6-WIRE Annex A, v0.3.0-rc.1 |", "| Document | ADEP-WI6-WIRE Annex A, v0.3.0 |"),
            (rc_status, released),
        ],
        "vectors/CATALOG.md": [(rc_status, released)],
        "README.md": [
            ("**Status: v0.3.0 release candidate 2** (branch `v0.3/wire-format-and-vector-catalog`). Independent review completed "
             "with no major issues; target tag January 15, 2027. The latest tagged release is `v0.2.0-phase0`.",
             f"**Status: v0.3.0, released {ld}.** Independently reviewed. The previous release is `v0.2.0-phase0`."),
            ("The manifest in this branch still describes `v0.2.0-phase0`; it is regenerated, with the vectors and tools added, "
             "when `v0.3.0` is tagged.",
             "From v0.3.0 it also covers the test vectors and tools. Earlier manifests and their receipts are kept in `releases/`."),
        ],
        "RELEASE-NOTES-v0.3.0.md": [
            ("**Status:** release candidate (`v0.3.0-rc.2`, December 17, 2026). Independent review completed with no major issues; "
             "target tag January 15, 2027.",
             f"**Status:** released {ld}. Independently reviewed (December 17, 2026)."),
            ("## Before the tag\n",
             "## Release integrity\n\n`RELEASE_MANIFEST.json` lists the SHA-256 digest of every released file, taken from the bytes "
             "git stores, and `RELEASE_MANIFEST.json.ots` anchors it with OpenTimestamps. The v0.2.0-phase0 manifest and receipt "
             "are kept in `releases/v0.2.0-phase0/`.\n\n## Release checklist (completed)\n"),
            ("4. Pull request merged into `main`.", "4. ~~Pull request merged into `main`.~~ Done December 17, 2026."),
            ("5. `RELEASE_MANIFEST.json` regenerated with the vectors and tools, timestamped with OpenTimestamps, `.zenodo.json` "
             "updated, `v0.3.0` tagged, and the Zenodo record published.",
             f"5. ~~`RELEASE_MANIFEST.json` regenerated with the vectors and tools, timestamped with OpenTimestamps, `.zenodo.json` "
             f"updated, `v0.3.0` tagged, and the Zenodo record published.~~ Done {ld}."),
        ],
        "CHANGELOG.md": [
            ("## [0.3.0] — unreleased (release candidate 0.3.0-rc.2, 2026-12-17)", f"## [0.3.0] — {date}"),
            ("### Not yet done\n- `RELEASE_MANIFEST.json` still describes v0.2.0-phase0; regenerated at the v0.3.0 tag.\n",
             "### Release\n- `RELEASE_MANIFEST.json` regenerated for v0.3.0; it now covers the test vectors and tools as well as "
             "the specifications and schemas. The v0.2.0-phase0 manifest and receipt are archived in `releases/v0.2.0-phase0/`.\n"),
        ],
    }


def preflight(apply):
    problems = []
    if not os.path.isdir(".git") or not os.path.isfile("RELEASE_MANIFEST.json"):
        sys.exit("Run this from the root of open-adep-spec.")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        problems.append(f"on branch '{branch}', not main")
    if git("status", "--porcelain"):
        problems.append("working tree has uncommitted changes")
    run(["git", "fetch", "-q", "origin", "main", "--tags"], check=False)
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main", check=False):
        problems.append("HEAD is not level with origin/main (pull or push first)")
    if git("tag", "--list", RELEASE):
        problems.append(f"tag {RELEASE} already exists")
    prev = json.load(open("RELEASE_MANIFEST.json", encoding="utf-8")).get("release")
    if prev != PREVIOUS:
        problems.append(f"current manifest is for {prev}, expected {PREVIOUS}")
    for p in problems:
        print("  PRE-FLIGHT:", p)
    if problems and apply:
        sys.exit("Fix the pre-flight problems above, then run again.")
    return not problems


def check_suite():
    print("Checking vectors against the schemas ...")
    r = run([sys.executable, "tools/check-vectors/check_vectors.py", "."], check=False)
    print("  " + (r.stdout.strip().splitlines() or ["(no output)"])[-1])
    if r.returncode != 0:
        sys.exit(r.stdout + r.stderr)
    print("Regenerating vectors and comparing with the committed bytes ...")
    tmp = tempfile.mkdtemp(prefix="adep-regen-")
    try:
        os.makedirs(os.path.join(tmp, "vectors"))
        run([sys.executable, "tools/generate-vectors/generate.py", tmp])
        committed = blob_hashes(prefix="vectors/")
        produced = {}
        for root, _, files in os.walk(os.path.join(tmp, "vectors")):
            for f in files:
                full = os.path.join(root, f)
                rel = os.path.relpath(full, tmp).replace(os.sep, "/")
                produced[rel] = hashlib.sha256(open(full, "rb").read()).hexdigest()
        committed.pop("vectors/CATALOG.md", None)
        diff = sorted(set(committed) ^ set(produced)) + sorted(k for k in committed if k in produced and committed[k][0] != produced[k])
        if diff:
            sys.exit("Regenerated vectors differ from the committed ones:\n  " + "\n  ".join(diff[:20]))
        print(f"  {len(produced)} files byte-identical")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def blob_hashes(prefix=""):
    """{path: (sha256, bytes)} for every tracked file at HEAD, read from git's stored bytes."""
    paths = [p for p in git("ls-files", "-z").split("\0") if p and p.startswith(prefix)]
    out = {}
    proc = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for p in paths:
        proc.stdin.write(f"HEAD:{p}\n".encode()); proc.stdin.flush()
        header = proc.stdout.readline().decode().split()
        if len(header) < 3 or header[1] != "blob":
            continue
        size = int(header[2]); data = proc.stdout.read(size); proc.stdout.read(1)
        out[p] = (hashlib.sha256(data).hexdigest(), size)
    proc.stdin.close(); proc.wait()
    return out


def apply_edits(date):
    for path, edits in status_edits(date).items():
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"Expected exactly one match in {path} for:\n  {old[:90]}...\nNothing was committed; run `git checkout .` and report this.")
            text = text.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
            f.write(text)
        print("  updated", path)


def archive_previous():
    dest = os.path.join("releases", PREVIOUS)
    os.makedirs(dest, exist_ok=True)
    for f in ("RELEASE_MANIFEST.json", "RELEASE_MANIFEST.json.ots"):
        if os.path.isfile(f):
            shutil.copy2(f, os.path.join(dest, f))
    print("  archived previous manifest and receipt in", dest)


def write_manifest():
    blobs = blob_hashes()
    arts = [{"path": p, "bytes": n, "sha256": h} for p, (h, n) in sorted(blobs.items())
            if p not in EXCLUDE_FILES and not p.startswith(EXCLUDE_PREFIXES)]
    manifest = {"schema_version": "1.0", "project": PROJECT, "release": RELEASE, "previous_release": PREVIOUS,
                "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "source_commit": git("rev-parse", "HEAD"), "hash_algorithm": "sha256",
                "hash_source": "git blobs at source_commit", "artifact_count": len(arts), "artifacts": arts}
    with open("RELEASE_MANIFEST.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2); f.write("\n")
    print(f"  RELEASE_MANIFEST.json: {len(arts)} files, source commit {manifest['source_commit'][:12]}")


def stamp():
    ots = shutil.which("ots")
    if not ots:
        print("  OpenTimestamps client not found: stamp manually (see next steps).")
        return False
    if os.path.isfile("RELEASE_MANIFEST.json.ots"):
        os.remove("RELEASE_MANIFEST.json.ots")
    r = run([ots, "stamp", "RELEASE_MANIFEST.json"], check=False)
    ok = r.returncode == 0 and os.path.isfile("RELEASE_MANIFEST.json.ots")
    print("  " + ("RELEASE_MANIFEST.json.ots created (pending Bitcoin confirmation)" if ok else "ots stamp failed: " + r.stderr.strip()))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True, help="release date, YYYY-MM-DD")
    ap.add_argument("--apply", action="store_true", help="make the edits and commits (default: dry run)")
    a = ap.parse_args()
    datetime.date.fromisoformat(a.date)
    print(f"{PROJECT} {RELEASE} release preparation ({'APPLY' if a.apply else 'dry run'}), date {a.date}")
    ok = preflight(a.apply)
    check_suite()
    if not a.apply:
        for path, edits in status_edits(a.date).items():
            text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
            bad = [o[:60] for o, _ in edits if text.count(o) != 1]
            print(("  ok  " if not bad else "  MISSING ") + path + ("" if not bad else f": {bad}"))
        print("\nDry run finished." + (" Pre-flight is clean." if ok else " Fix the pre-flight items before --apply."))
        return
    archive_previous()
    apply_edits(a.date)
    git("add", "-A")
    git("-c", "core.autocrlf=false", "commit", "-q", "-m", f"Release {RELEASE}: final status")
    write_manifest()
    stamped = stamp()
    git("add", "-A")
    git("commit", "-q", "-m", f"Release {RELEASE}: manifest" + (" and OpenTimestamps receipt" if stamped else ""))
    head = git("rev-parse", "--short", "HEAD")
    print(f"\nDone. Two commits on main, ending at {head}. Nothing has been pushed.\n\nNext steps (TAG-DAY.md has details):")
    if not stamped:
        print("  ots stamp RELEASE_MANIFEST.json && git add RELEASE_MANIFEST.json.ots && git commit -m \"Add OpenTimestamps receipt for v0.3.0\"")
    print("  git push origin main")
    print(f"  Create the GitHub release {RELEASE} on main (this creates the tag; Zenodo archives it if the integration is on)")
    print("  A few hours later: ots upgrade RELEASE_MANIFEST.json.ots, commit and push the upgraded receipt")


if __name__ == "__main__":
    main()
