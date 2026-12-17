# Tag day: releasing Open ADEP v0.3.0

Target date: **January 15, 2027**. About 30 minutes of hands-on work, plus a check a few hours later.

## Before the day

- [ ] This release-preparation branch is merged into `main` (it adds this guide, the script, `.zenodo.json` and `.gitattributes`).
- [ ] Zenodo's GitHub integration is switched on for `cleartaskai/open-adep-spec` (zenodo.org → GitHub → toggle the repository). Without it, upload the release archive to Zenodo by hand.
- [ ] On your PC: Python 3.10 or later, git, and the packages below.

```
pip install rfc8785 "cryptography>=43" "jsonschema>=4.18" opentimestamps-client
```

## On the day

### 1. Update your clone

```
git checkout main
git pull
```

### 2. Dry run (changes nothing)

```
python tools/release/prepare_release.py --date 2027-01-15
```

It checks that you are on an up-to-date, clean `main`; that all vectors pass `check-vectors`; that regenerating the vectors gives byte-identical files; and that every status line it will change is where it expects. Stop and ask if anything fails.

### 3. Prepare the release

```
python tools/release/prepare_release.py --date 2027-01-15 --apply
```

This makes two commits on `main`, without pushing:

1. **"Release v0.3.0: final status"**: switches WI-6, Annex A, the catalog, README, release notes and changelog from "release candidate" to "released", and archives the v0.2.0-phase0 manifest and receipt in `releases/v0.2.0-phase0/`.
2. **"Release v0.3.0: manifest and OpenTimestamps receipt"**: a new `RELEASE_MANIFEST.json` listing the SHA-256 of every released file (read from git's stored bytes, so line-ending settings cannot change it), and its receipt `RELEASE_MANIFEST.json.ots`.

If the OpenTimestamps client was not found, the script says so. Then run:

```
ots stamp RELEASE_MANIFEST.json
git add RELEASE_MANIFEST.json.ots
git commit -m "Add OpenTimestamps receipt for v0.3.0"
```

### 4. Push

```
git push origin main
```

### 5. Create the release and tag on GitHub

1. Repository → **Releases** → **Draft a new release**.
2. **Choose a tag** → type `v0.3.0` → **Create new tag on publish**; target `main`.
3. Title: `Open ADEP v0.3.0: Wire Format, Schemas and Conformance Test Vectors`.
4. Description: paste `RELEASE-NOTES-v0.3.0.md`.
5. **Publish release**. Zenodo, if connected, archives it within minutes and mints a DOI.

### 6. A few hours later: confirm the timestamp

The receipt starts as "pending" and becomes a Bitcoin proof after a block confirms it (as happened for v0.2.0-phase0).

```
git pull
ots upgrade RELEASE_MANIFEST.json.ots
ots verify RELEASE_MANIFEST.json.ots
git add RELEASE_MANIFEST.json.ots
git commit -m "Upgrade OpenTimestamps receipt for v0.3.0"
git push origin main
```

The upgraded receipt lands on `main` after the tag. That is expected: the tag fixes the manifest, and the receipt only proves when that manifest existed.

### 7. After the release

- [ ] Add the Zenodo DOI badge to `README.md` and the DOI to `CHANGELOG.md`.
- [ ] Delete the `v0.3/wire-format-and-vector-catalog` and `release/v0.3.0-prep` branches.
- [ ] Tell adep-core (Sprint B starts January 18), the verifier builder and Northwind that v0.3.0 is the version to pin.

## If something goes wrong

- **A step fails before the push:** nothing has left your PC. `git reset --hard origin/main` undoes the script's commits; fix the cause and start again.
- **Wrong content after pushing, before tagging:** fix it with a normal commit on `main`, then rerun from step 2 with a fresh manifest.
- **A problem after tagging:** do not move or delete the tag. Release `v0.3.1` with the fix and a changelog entry.
