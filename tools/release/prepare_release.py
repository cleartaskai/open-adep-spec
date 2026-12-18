#!/usr/bin/env python3
"""Open ADEP release preparation, v0.3.1.

v0.3.1 has the same specification and schemas as v0.3.0. It exists because the
v0.3.0 tag was cut before this script ran, so v0.3.0 carries release-candidate status
text and the old v0.2.0-phase0 manifest. v0.3.1 also makes the vector generator produce
identical bytes on every platform (UTF-8/LF text; its own DEFLATE encoder instead of the
platform's zlib). That re-encodes the two DEFLATE containers listed in VECTOR_REENCODED;
they decode to exactly the same entries, and no expected result changes.

Run from the repository root, on an up-to-date `main`, in this order:

    python tools/release/prepare_release.py --date 2026-12-17            (dry run: checks only)
    python tools/release/prepare_release.py --date 2026-12-17 --apply    (two local commits)
    python tools/release/prepare_release.py --verify                     (gate: must say READY TO PUSH)

--apply never pushes, tags or publishes. --verify changes nothing; it checks that the
release commits are really there before anything leaves your PC.

Requires: Python 3.10+, git, rfc8785, cryptography>=43, jsonschema>=4.18.
Optional: opentimestamps-client (provides the `ots` command) to stamp the manifest.
"""
import argparse, datetime, hashlib, json, os, shutil, subprocess, sys, tempfile

RELEASE = "v0.3.1"
SUPERSEDES = "v0.3.0"                 # tagged with incomplete packaging; same normative content
PREVIOUS_MANIFEST = "v0.2.0-phase0"   # the manifest currently in the tree
PROJECT = "Open ADEP"
EXCLUDE_PREFIXES = ("releases/",)
EXCLUDE_FILES = {"RELEASE_MANIFEST.json", "RELEASE_MANIFEST.json.ots"}
ROOT_ALLOWED = {".gitattributes", ".gitignore", ".zenodo.json", "CHANGELOG.md", "LICENSE.txt", "README.md",
                "RELEASE-NOTES-v0.3.0.md", "RELEASE-NOTES-v0.3.1.md", "RELEASE_MANIFEST.json",
                "RELEASE_MANIFEST.json.ots", "releases", "schemas", "spec", "tools", "vectors"}
VECTOR_REENCODED = {"vectors/TV-EXP-01/input/reimported.adep.zip", "vectors/TV-EXP-02/input/reimported.adep.zip"}
RC_STATUS = "| Status | v0.3.0 release candidate. Normative when v0.3.0 is tagged, after independent review |"


def run(cmd, check=True, **kw):
    r = subprocess.run(cmd, check=False, capture_output=True, text=True, **kw)
    if check and r.returncode != 0:
        sys.exit(f"FAILED: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r


def git_bytes(*args):
    r = subprocess.run(["git", *args], capture_output=True)
    return r.returncode, r.stdout


def git(*args, check=True):
    return run(["git", *args], check=check).stdout.strip()


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def status_edits(date):
    """Exact replacements from release-candidate wording to released wording. Each must match exactly once."""
    ld = long_date(date)
    released = f"| Status | Normative. Released in Open ADEP {RELEASE} on {date} (same normative content as {SUPERSEDES}) |"
    return {
        "spec/WI-6-wire-format/wire-format-v0-draft.md": [
            ("| Document | ADEP-WI6-WIRE-v0.3.0-rc.2 |", f"| Document | ADEP-WI6-WIRE-{RELEASE} |"),
            (RC_STATUS, released),
            ("| v0.3.0-rc.2 | 2026-12-17 | Independent review completed with no major issues; §9 points 4 to 7 confirmed; N-3 rights confirmed |",
             "| v0.3.0-rc.2 | 2026-12-17 | Independent review completed with no major issues; §9 points 4 to 7 confirmed; N-3 rights confirmed |\n"
             f"| {RELEASE} | {date} | Released. Normative content identical to rc.2 and to the {SUPERSEDES} tag; {RELEASE} corrects release packaging only |"),
        ],
        "spec/WI-6-wire-format/annex-a-failure-codes.md": [
            ("| Document | ADEP-WI6-WIRE Annex A, v0.3.0-rc.1 |", f"| Document | ADEP-WI6-WIRE Annex A, {RELEASE} |"),
            (RC_STATUS, released),
        ],
        "vectors/CATALOG.md": [(RC_STATUS, released)],
        "README.md": [
            ("**Status: v0.3.0 release candidate 2** (branch `v0.3/wire-format-and-vector-catalog`). Independent review completed "
             "with no major issues; target tag January 15, 2027. The latest tagged release is `v0.2.0-phase0`.",
             f"**Status: {RELEASE}, released {ld}.** Independently reviewed. {RELEASE} has the same specification and schemas "
             f"as `{SUPERSEDES}` and corrects its release packaging; use `{RELEASE}`. The release before v0.3 is `v0.2.0-phase0`."),
            ("The manifest in this branch still describes `v0.2.0-phase0`; it is regenerated, with the vectors and tools added, "
             "when `v0.3.0` is tagged.",
             "From v0.3.1 it also covers the test vectors and tools. Earlier manifests and their receipts are kept in `releases/`."),
        ],
        "RELEASE-NOTES-v0.3.0.md": [
            ("**Status:** release candidate (`v0.3.0-rc.2`, December 17, 2026). Independent review completed with no major issues; "
             "target tag January 15, 2027.",
             f"**Status:** content released {ld}. The `{SUPERSEDES}` tag carries this content but incomplete release packaging; "
             f"use `{RELEASE}`, which has the same specification and schemas and is correctly packaged (see `RELEASE-NOTES-v0.3.1.md`)."),
            ("## Before the tag\n",
             f"## Release integrity\n\nSee `RELEASE-NOTES-v0.3.1.md`. The `{RELEASE}` manifest lists every released file and is "
             "anchored with OpenTimestamps.\n\n## Release checklist (completed)\n"),
            ("4. Pull request merged into `main`.", "4. ~~Pull request merged into `main`.~~ Done December 17, 2026."),
            ("5. `RELEASE_MANIFEST.json` regenerated with the vectors and tools, timestamped with OpenTimestamps, `.zenodo.json` "
             "updated, `v0.3.0` tagged, and the Zenodo record published.",
             f"5. ~~`RELEASE_MANIFEST.json` regenerated with the vectors and tools, timestamped with OpenTimestamps, `.zenodo.json` "
             f"updated, and the release tagged.~~ Done {ld} as `{RELEASE}`."),
        ],
        "CHANGELOG.md": [
            ("## [0.3.0] — unreleased (release candidate 0.3.0-rc.2, 2026-12-17)",
             f"## [0.3.1] — {date}\n\nPackaging and reproducibility fix. Specification and schemas are identical to 0.3.0.\n\n"
             "### Fixed\n- Status text switched from \"release candidate\" to \"released\".\n"
             "- The vector generator writes UTF-8 with LF line endings on every platform, so regenerating on Windows "
             "reproduces the committed bytes.\n"
             "- The vector generator compresses with its own deterministic DEFLATE encoder instead of the platform's zlib, "
             "whose output differs between builds. The `reimported.adep.zip` containers of TV-EXP-01 and TV-EXP-02 were "
             "re-encoded as a result; they decode to exactly the same entries, and their expected results are unchanged.\n"
             "- `RELEASE_MANIFEST.json` regenerated for this release, now covering the test vectors and tools; anchored with "
             "OpenTimestamps. The v0.2.0-phase0 manifest and receipt are archived in `releases/v0.2.0-phase0/`.\n"
             "- Removed files committed by mistake on the 0.3.0 tag (eight `.patch` files, a pip output file, a renamed receipt).\n\n"
             f"## [0.3.0] — {date}\n\nTagged with incomplete release packaging; use 0.3.1."),
            ("### Not yet done\n- `RELEASE_MANIFEST.json` still describes v0.2.0-phase0; regenerated at the v0.3.0 tag.\n", ""),
        ],
    }


def stray_root_entries():
    """Root entries that are neither expected nor ignored by .gitignore (ignored files can never be committed)."""
    out = []
    for e in sorted(os.listdir(".")):
        if e in ROOT_ALLOWED or e == ".git":
            continue
        if run(["git", "check-ignore", "-q", e], check=False).returncode == 0:
            continue
        out.append(e)
    return out


def preflight(apply):
    problems = []
    if not os.path.isdir(".git") or not os.path.isfile("RELEASE_MANIFEST.json"):
        sys.exit("Run this from the root of open-adep-spec (the folder that contains RELEASE_MANIFEST.json).")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        problems.append(f"you are on branch '{branch}'; run: git checkout main")
    dirty = git("status", "--porcelain", "--untracked-files=all")
    if dirty:
        problems.append("the folder has uncommitted or untracked files (move them out of the repository folder, "
                        "or run `git restore .` for edits you do not want):\n      " + "\n      ".join(dirty.splitlines()[:15]))
    strays = stray_root_entries()
    if strays:
        problems.append("unexpected files in the repository root: " + ", ".join(strays))
    run(["git", "fetch", "-q", "origin", "main", "--tags"], check=False)
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main", check=False):
        problems.append("your main is not level with GitHub; run: git pull")
    if git("tag", "--list", RELEASE):
        problems.append(f"tag {RELEASE} already exists")
    if not git("tag", "--list", SUPERSEDES):
        problems.append(f"tag {SUPERSEDES} not found locally; run: git fetch --tags")
    prev = json.load(open("RELEASE_MANIFEST.json", encoding="utf-8")).get("release")
    if prev != PREVIOUS_MANIFEST:
        problems.append(f"current manifest is for {prev}, expected {PREVIOUS_MANIFEST}")
    changed = set(git("diff", "--name-only", SUPERSEDES, "HEAD", "--", "spec", "schemas", "vectors", check=False).split())
    if changed - VECTOR_REENCODED:
        problems.append(f"specification, schemas or vectors differ from {SUPERSEDES}; v0.3.1 must not change them:\n      "
                        + "\n      ".join(sorted(changed - VECTOR_REENCODED)))
    elif changed != VECTOR_REENCODED:
        problems.append("the generator fix (pull request #5) is not on main yet: expected re-encoded vector containers "
                        + ", ".join(sorted(VECTOR_REENCODED - changed)))
    for p in problems:
        print("  PRE-FLIGHT:", p)
    if not problems:
        print("  pre-flight clean")
    if problems and apply:
        sys.exit("\nStopped: fix the pre-flight items above, then run the dry run again.")
    return not problems


def blob_hashes(prefix="", rev="HEAD"):
    """{path: (sha256, size)} for every tracked file at rev, read from git's stored bytes (not the working tree)."""
    paths = [p for p in git("ls-tree", "-r", "--name-only", "-z", rev).split("\0") if p and p.startswith(prefix)]
    out = {}
    proc = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for p in paths:
        proc.stdin.write(f"{rev}:{p}\n".encode()); proc.stdin.flush()
        header = proc.stdout.readline().decode().split()
        if len(header) < 3 or header[1] != "blob":
            continue
        size = int(header[2]); data = proc.stdout.read(size); proc.stdout.read(1)
        out[p] = (hashlib.sha256(data).hexdigest(), size)
    proc.stdin.close(); proc.wait()
    return out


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
        committed = {k: v[0] for k, v in blob_hashes(prefix="vectors/").items()}
        committed.pop("vectors/CATALOG.md", None)
        produced = {}
        for root, _, files in os.walk(os.path.join(tmp, "vectors")):
            for f in files:
                full = os.path.join(root, f)
                produced[os.path.relpath(full, tmp).replace(os.sep, "/")] = hashlib.sha256(open(full, "rb").read()).hexdigest()
        diff = sorted(set(committed) ^ set(produced)) + sorted(k for k in committed if k in produced and committed[k] != produced[k])
        if diff:
            sys.exit("Regenerated vectors differ from the committed ones:\n  " + "\n  ".join(diff[:20]))
        print(f"  {len(produced)} files byte-identical")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def apply_edits(date):
    for path, edits in status_edits(date).items():
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"Expected exactly one match in {path} for:\n  {old[:90]}...\n"
                         "Nothing was committed. Run `git restore .` and report this.")
            text = text.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
            f.write(text)
        print("  updated", path)


def archive_previous():
    dest = os.path.join("releases", PREVIOUS_MANIFEST)
    os.makedirs(dest, exist_ok=True)
    for f in ("RELEASE_MANIFEST.json", "RELEASE_MANIFEST.json.ots"):
        if os.path.isfile(f):
            shutil.copy2(f, os.path.join(dest, f))
    print("  archived the previous manifest and receipt in", dest.replace(os.sep, "/"))


def manifest_artifacts(rev="HEAD"):
    return [{"path": p, "bytes": n, "sha256": h} for p, (h, n) in sorted(blob_hashes(rev=rev).items())
            if p not in EXCLUDE_FILES and not p.startswith(EXCLUDE_PREFIXES)]


def write_manifest():
    arts = manifest_artifacts()
    manifest = {"schema_version": "1.0", "project": PROJECT, "release": RELEASE, "supersedes": SUPERSEDES,
                "previous_manifest": PREVIOUS_MANIFEST,
                "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "source_commit": git("rev-parse", "HEAD"), "hash_algorithm": "sha256",
                "hash_source": "git blobs at source_commit", "artifact_count": len(arts), "artifacts": arts}
    with open("RELEASE_MANIFEST.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2); f.write("\n")
    print(f"  RELEASE_MANIFEST.json: {len(arts)} files, source commit {manifest['source_commit'][:12]}")


def stamp():
    ots = shutil.which("ots")
    if os.path.isfile("RELEASE_MANIFEST.json.ots"):
        os.remove("RELEASE_MANIFEST.json.ots")   # the old v0.2 receipt is archived; a stale one must not stay here
    if not ots:
        print("  The `ots` command was not found, so the manifest is NOT stamped yet (guide step B6).")
        return False
    r = run([ots, "stamp", "RELEASE_MANIFEST.json"], check=False)
    ok = r.returncode == 0 and os.path.isfile("RELEASE_MANIFEST.json.ots")
    if not ok and os.path.isfile("RELEASE_MANIFEST.json.ots"):
        os.remove("RELEASE_MANIFEST.json.ots")
    print("  " + ("RELEASE_MANIFEST.json.ots created (pending Bitcoin confirmation)" if ok
                  else "ots stamp failed, so the manifest is NOT stamped yet: " + (r.stderr or r.stdout).strip()))
    return ok


def verify():
    """Read-only gate before pushing and tagging."""
    print(f"Verifying {RELEASE} before push and tag ...")
    fails = []
    try:
        m = json.loads(run(["git", "show", "HEAD:RELEASE_MANIFEST.json"]).stdout)
    except ValueError:
        sys.exit("  FAIL: RELEASE_MANIFEST.json at HEAD is not valid JSON")
    if m.get("release") != RELEASE:
        fails.append(f"manifest at HEAD is for {m.get('release')}, not {RELEASE} (did --apply run?)")
    else:
        src = m.get("source_commit", "")
        want = {a["path"]: a["sha256"] for a in manifest_artifacts(rev=src)} if src else {}
        got = {a["path"]: a["sha256"] for a in m.get("artifacts", [])}
        if want != got:
            fails.append("manifest hashes do not match the files at its source commit")
        changed = git("diff", "--name-only", src, "HEAD", check=False).split()
        if any(p not in EXCLUDE_FILES for p in changed):
            fails.append("files changed after the manifest was made: " + ", ".join(p for p in changed if p not in EXCLUDE_FILES))
        print(f"  manifest: {RELEASE}, {len(got)} files, hashes match source commit {src[:12]}")
    ots_note = ""
    rc_receipt, receipt = git_bytes("show", "HEAD:RELEASE_MANIFEST.json.ots")
    rc_archived, archived = git_bytes("show", f"HEAD:releases/{PREVIOUS_MANIFEST}/RELEASE_MANIFEST.json.ots")
    if rc_receipt != 0:
        fails.append("RELEASE_MANIFEST.json.ots is missing at HEAD")
    elif rc_archived == 0 and receipt == archived:
        fails.append("RELEASE_MANIFEST.json.ots is still the v0.2.0-phase0 receipt: stamp the new manifest (guide step B6)")
    ots = shutil.which("ots")
    if ots and rc_receipt == 0:
        r = run([ots, "info", "RELEASE_MANIFEST.json.ots"], check=False)
        digest = hashlib.sha256(git_bytes("show", "HEAD:RELEASE_MANIFEST.json")[1]).hexdigest()
        if digest not in r.stdout:
            fails.append("the receipt does not refer to the current manifest")
        else:
            ots_note = " (receipt matches the manifest)"
    rc_markers = [RC_STATUS, "release candidate 2", "unreleased (release candidate", "target tag January 15, 2027"]
    for path in status_edits("2000-01-01"):
        text = git_bytes("show", f"HEAD:{path}")[1].decode("utf-8", "replace")
        if any(mk in text for mk in rc_markers):
            fails.append(f"{path} still has release-candidate wording")
    strays = [p for p in git("ls-tree", "--name-only", "HEAD").split() if p not in ROOT_ALLOWED]
    if strays:
        fails.append("unexpected files in the repository root at HEAD: " + ", ".join(strays))
    if git("tag", "--list", RELEASE):
        fails.append(f"tag {RELEASE} already exists")
    if git("status", "--porcelain", "--untracked-files=all"):
        fails.append("the working tree is not clean")
    for f in fails:
        print("  FAIL:", f)
    if fails:
        sys.exit("\nNOT READY. Do not push or tag. Fix the items above.")
    print(f"  receipt present{ots_note}; status text final; no stray files")
    print(f"\nREADY TO PUSH. Next: git push origin main, then create the {RELEASE} release on GitHub.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="release date, YYYY-MM-DD (dry run and --apply)")
    ap.add_argument("--apply", action="store_true", help="make the edits and the two commits")
    ap.add_argument("--verify", action="store_true", help="read-only check before pushing and tagging")
    a = ap.parse_args()
    if a.verify:
        return verify()
    if not a.date:
        sys.exit("--date YYYY-MM-DD is required (or use --verify)")
    datetime.date.fromisoformat(a.date)
    print(f"{PROJECT} {RELEASE} release preparation ({'APPLY' if a.apply else 'dry run'}), date {a.date}")
    ok = preflight(a.apply)
    check_suite()
    if not a.apply:
        bad_any = False
        for path, edits in status_edits(a.date).items():
            text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
            bad = [o[:60] for o, _ in edits if o and text.count(o) != 1]
            bad_any |= bool(bad)
            print(("  ok  " if not bad else "  MISSING ") + path + ("" if not bad else f": {bad}"))
        print("\nDry run finished. " + ("Everything is ready for --apply." if ok and not bad_any
                                       else "Fix the items above before --apply."))
        return
    archive_previous()
    apply_edits(a.date)
    git("add", "-A")
    git("commit", "-q", "-m", f"Release {RELEASE}: final status")
    write_manifest()
    stamped = stamp()
    git("add", "-A")
    git("commit", "-q", "-m", f"Release {RELEASE}: manifest" + (" and OpenTimestamps receipt" if stamped else ""))
    print(f"\nTwo commits made on main, ending at {git('rev-parse', '--short', 'HEAD')}. Nothing has been pushed.")
    if not stamped:
        print("The manifest is not stamped yet: run the three commands in guide step B6, then --verify.")
    else:
        print(f"Next: python tools/release/prepare_release.py --verify")


if __name__ == "__main__":
    main()
