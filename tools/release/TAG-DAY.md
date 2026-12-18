# Releasing Open ADEP v0.3.1

v0.3.1 has the same content as v0.3.0 and fixes its packaging (see `RELEASE-NOTES-v0.3.1.md`). These steps are written for the **Windows Command Prompt** (`cmd`). Follow them in order. If any step does not show the expected result, **stop**: nothing reaches GitHub until step B9.

## Rules that prevent the v0.3.0 problems

1. **Keep patch files and downloads outside the repository folder**, for example in `Downloads`. A stray file makes the script stop, by design.
2. **Always put quotes around version requirements** in `pip` commands: `"jsonschema>=4.18"`. Without quotes, `cmd` reads `>` as "write output to a file".
3. **Do not stamp, tag or publish by hand** unless a step below says so.
4. **Do not push until `--verify` prints `READY TO PUSH`.**

## Part B: release (after the fix is merged into main)

**B1. Open Command Prompt in the repository folder**

```
cd /d "<your open-adep-spec folder>"
```

**B2. Update main and tags**

```
git checkout main
git pull
git fetch --tags
```

Expected: `Already on 'main'` or `Switched to branch 'main'`, and the pull ends without errors.

**B3. Check the tools**

```
python --version
git --version
ots --version
```

Expected: Python 3.10 or later; a git version; an `ots` version. If `ots` is not found, install it (quotes matter):

```
python -m pip install rfc8785 "cryptography>=43" "jsonschema>=4.18" opentimestamps-client
```

**B4. Confirm the folder is clean**

```
git status
```

Expected: `nothing to commit, working tree clean`. If anything is listed, move it out of the folder (or run `git restore .` for edits you do not want), then repeat.

**B5. Dry run (changes nothing)**

```
python tools\release\prepare_release.py --date 2026-12-17
```

Expected last line: `Dry run finished. Everything is ready for --apply.` Any `PRE-FLIGHT:` or `MISSING` line means stop and fix that item first.

**B6. Prepare the release (two local commits)**

```
python tools\release\prepare_release.py --date 2026-12-17 --apply
```

Expected: `updated ...` for six files, `RELEASE_MANIFEST.json: ... files`, `RELEASE_MANIFEST.json.ots created`, and `Two commits made on main`.

If it says the manifest is **NOT stamped**, run:

```
ots stamp RELEASE_MANIFEST.json
git add RELEASE_MANIFEST.json.ots
git commit -m "Stamp the v0.3.1 manifest"
```

**B7. Verify (read-only gate)**

```
python tools\release\prepare_release.py --verify
```

Expected last line: `READY TO PUSH.` If it prints `NOT READY`, do not push. Undo with `git reset --hard origin/main` and report the message.

**B8. Look at the commits**

```
git log --oneline -4
```

Expected at the top: `Release v0.3.1: manifest and OpenTimestamps receipt` (or `Stamp the v0.3.1 manifest`), then `Release v0.3.1: final status`.

**B9. Push**

```
git push origin main
```

**B10. Create the v0.3.1 release on GitHub**

1. Open `https://github.com/cleartaskai/open-adep-spec/releases` and click **Draft a new release**.
2. Click **Choose a tag**, type `v0.3.1`, and click **Create new tag: v0.3.1 on publish**.
3. **Target:** `main`.
4. **Release title:** `Open ADEP v0.3.1: Wire Format, Schemas and Conformance Test Vectors`.
5. **Description:** paste the contents of `RELEASE-NOTES-v0.3.1.md`.
6. Leave **Set as the latest release** ticked; leave **Set as a pre-release** unticked.
7. Click **Publish release**.

**B11. Mark v0.3.0 as superseded**

1. On the Releases page, open **v0.3.0** and click the pencil (**Edit**).
2. Add this as the first line of the description: `Superseded by v0.3.1 (packaging fix, identical content). Use v0.3.1.`
3. Click **Update release**. Do not delete the release or its tag.

**B12. Check Zenodo** (if the GitHub integration is on): within a few minutes, v0.3.1 appears as a new version of the record. Note its DOI.

## Part C: a few hours later, confirm the timestamp

`ots verify` on its own needs a Bitcoin Core node running on the same PC; without one it stops with
`Could not connect to Bitcoin node`. That message is not a problem with the receipt. Use the steps below instead.

```
cd /d "<your open-adep-spec folder>"
git checkout main
git pull
ots upgrade RELEASE_MANIFEST.json.ots
ots info RELEASE_MANIFEST.json.ots
```

Expected: `ots info` shows a line with `BitcoinBlockHeaderAttestation(` and a block number. If it shows only
`PendingAttestation` lines, the timestamp is not anchored yet: wait a few hours and repeat `ots upgrade` and `ots info`.
Leftover `PendingAttestation` lines next to a Bitcoin attestation are normal.

Then check the receipt against the manifest without a node:

```
ots --no-bitcoin verify RELEASE_MANIFEST.json.ots
```

For an independent check against Bitcoin, open https://opentimestamps.org, drop `RELEASE_MANIFEST.json.ots`
on the page, then drop `RELEASE_MANIFEST.json` when asked. It should report the Bitcoin block and date.

Commit the upgraded receipt:

```
git status
git add RELEASE_MANIFEST.json.ots
git commit -m "Upgrade OpenTimestamps receipt for v0.3.1"
git push origin main
```

`git status` should list only `RELEASE_MANIFEST.json.ots` as modified. `ots upgrade` may leave a `RELEASE_MANIFEST.json.ots.bak` file; it is ignored by `.gitignore`, so do not add it.

The release tag keeps the original, pending receipt; `main` holds the upgraded one. Tags are never moved, and anyone
can upgrade the tagged receipt the same way. For v0.3.1 the manifest is anchored in Bitcoin block 980623.

## Part D: tidy up

1. On GitHub, open **Branches** and delete `v0.3/wire-format-and-vector-catalog`, `release/v0.3.0-prep` and `fix/v0.3.1`.
2. Locally:

```
git checkout main
git branch -D v0.3/wire-format-and-vector-catalog release/v0.3.0-prep fix/v0.3.1
git fetch --prune
```

3. Add the Zenodo DOI badge to `README.md` in a normal pull request.
4. Tell adep-core, the verifier builder and the Northwind team to pin **v0.3.1**.
