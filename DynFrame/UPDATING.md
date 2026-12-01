# Updating DynFrame inside FreeCAD

Two ways. Use the **zip** one unless you have a reason not to — it needs a
single HTTPS connection, so it works on networks that block GitHub's API.

## 1. Zip (recommended, one connection)

Paste into FreeCAD's **Python console** (View → Panels → Python console):

```python
exec(open(r"<path to>\update_dynframe.py").read())
```

…or paste the body of `update_dynframe.py` directly. It downloads
`codeload.github.com/.../zip/refs/heads/<branch>` once, then extracts the
`DynFrame/` folder over your `Mod/DynFrame`. Restart FreeCAD afterwards and
select the DynFrame workbench.

## 2. Per-file via the GitHub API

The older one-liner walks `api.github.com/repos/.../contents/...`, one request
per directory. It is fine on an open network, but **`api.github.com` is a
different host from `github.com`**, and plenty of corporate networks allow the
second while silently dropping the first. The symptom is:

```
TimeoutError: [WinError 10060] A connection attempt failed because the
connected party did not properly respond ...
```

That is the network, not the script — switch to method 1.

## 3. Fully manual (no network from FreeCAD at all)

1. In a browser, download
   `https://github.com/AEmmanueln/dyncad-studio/archive/refs/heads/<branch>.zip`
2. Unzip it.
3. Copy the `DynFrame` folder over
   `%APPDATA%\FreeCAD\Mod\DynFrame`
   (the exact target is whatever `FreeCAD.getUserAppDataDir()` prints in the
   Python console, plus `Mod\DynFrame`).
4. Restart FreeCAD.

## Checking it worked

In the Python console:

```python
import dynframe_commands, FreeCADGui
print(len([c for c in FreeCADGui.listCommands() if c.startswith("DynFrame_")]))
```

You should see **94**. If a command is missing, you have a partial copy —
re-run the update.
