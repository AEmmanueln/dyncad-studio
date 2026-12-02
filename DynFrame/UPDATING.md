# Updating DynFrame inside FreeCAD

Run `update_dynframe.py`. Paste the whole file into FreeCAD's **Python
console** (View -> Panels -> Python console), or:

```python
exec(open(r"C:\path\to\update_dynframe.py").read())
```

Then restart FreeCAD and select the DynFrame workbench.

It fetches 115 plain files from `raw.githubusercontent.com`, each **retried
and resumable**. Re-running is safe — just run it again if anything failed.

## If it fails

The three failure modes, and what each one means:

**`TimeoutError: [WinError 10060] A connection attempt failed...`**
A *connect* timeout. The host never answered. The old updater used
`api.github.com`, which is a **different host from `github.com`** — plenty of
corporate networks allow the second while silently dropping the first. The
current updater does not use the API at all.

**`TimeoutError: The read operation timed out`** part-way through
A *transfer* stall: the connection was fine, then data stopped arriving.
Scanning / DLP proxies routinely hold or drop **.zip** downloads this way,
which is why this updater fetches plain `.py` and `.svg` files instead of an
archive. Each file also resumes with HTTP Range, so a stall costs seconds
rather than the file. If a file still fails after 8 attempts the script names
it and you can simply re-run.

**Some files listed as FAILED at the end**
Your copy is incomplete — do not use it. Re-run the script; it refetches.

## Fully manual (no network from FreeCAD)

1. Download
   `https://github.com/AEmmanueln/dyncad-studio/archive/refs/heads/claude/sleepy-ramanujan-96b3y6.zip`
   in a browser.
2. Unzip it.
3. Copy the inner `DynFrame` folder over `Mod\DynFrame` inside the directory
   that `FreeCAD.getUserAppDataDir()` prints in the Python console.
4. Restart FreeCAD.

## Confirming it worked

**Order matters.** FreeCAD registers a workbench's commands when the workbench
is *activated*, not when its files appear on disk, so:

1. Close FreeCAD completely and reopen it. A successful download changes
   nothing in the session that ran it.
2. Select **DynFrame** in the workbench dropdown.
3. Only then:

```python
import FreeCADGui
print(len([c for c in FreeCADGui.listCommands() if c.startswith("DynFrame_")]))
```

Expect **96**.

- **0** — almost always step 2 was skipped (or FreeCAD was not restarted).
  It does *not* mean the download failed. If you did both and still get 0,
  open View -> Panels -> Report view, switch to DynFrame again, and read the
  error there: that is the workbench failing to import, not a missing file.
- **Any other number** — a partial copy. Re-run the updater.

## For maintainers

`MANIFEST.txt` is the file list the updater reads, so **regenerate it whenever
files are added or removed**:

```sh
git ls-files DynFrame | sed 's|^DynFrame/||' \
  | grep -vE '^(tests/|MANIFEST\.txt$|\.gitignore$)' | sort > DynFrame/MANIFEST.txt
```

`tests/test_updater.py` injects two mid-transfer stalls into the largest
module and asserts the resumed bytes match the repository copy exactly, so a
resume cannot quietly assemble a corrupt file. It needs network access.
