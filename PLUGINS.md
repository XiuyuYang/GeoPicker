# GeoPicker Plugin Guide

Drop a `.py` file into `plugins/` (do not start the name with `_`). Plugins are scanned on launch.

## Contract

| Item | Meaning |
|------|---------|
| `PLUGIN_META` | Required: `id`, `name`. Optional: `version`, `author`, `runner`, `order`, `description` |
| `runner` | `mayapy` (default) or `external` |
| `order` | Optional number controlling panel order (lower = left/top first; default `100`) |
| `description` | Optional panel tooltip explaining the algorithm |
| Return value | Absolute path to an output **FBX** |
| Percentage | `options["percentage"]` = face **keep** percent (higher = more faces) |
| Output name | Framework sets `options["_output_stem"]` — use it for the FBX filename (do not rely only on the imported Maya node name) |
| Python | Maya 2020 = **Python 2.7** — no `f"..."` strings |

Parallelism: up to 4 workers by default (`GEOPICKER_MAX_WORKERS`). Each `mayapy` process may consume a Maya license.

## Built-in plugins

| Order | Path | Id | Algorithm |
|-------|------|----|-----------|
| 10 | `maya_polyreduce.py` | `maya_polyreduce` | Maya PolyReduce balanced edge collapse |
| 20 | `maya_polyreduce_hard.py` | `maya_polyreduce_hard` | Maya PolyReduce hard-surface preset (borders, hard/crease edges, UV borders, quad weight) |
| 30 | `maya_remesh.py` | `maya_remesh` | Maya polyRemesh adaptive planar remeshing (approx. edge length from keep %) |
| 40 | `houdini_fbx.py` | `houdini_fbx` | Houdini PolyReduce 2.0 balanced |
| 50 | `houdini_hard_surface.py` | `houdini_hard_surface` | Houdini PolyReduce 2.0 hard-surface preset (quads, boundary/UV-seam weights) |

Maya plugins share `_maya_reduce_common.py`; Houdini plugins share `_houdini_common.py`.
Files starting with `_` are helpers and are not loaded as plugins. Each Houdini plugin uses its own temp-file suffix tag so parallel jobs do not collide.

Maya `polyRemesh` collapses planar hard-surface regions aggressively and does not honour an exact target triangle count, so `maya_remesh` estimates an approximate `maxEdgeLength` from the mesh surface area and the keep-% face budget.

Maya's PolyReduce boundary/hard-edge/crease/map-border flags only change behaviour meaningfully once their `*Weight` values are non-zero, so `maya_polyreduce_hard` sets all four weights to `1.0` alongside `compactness=0.5`.

## Per-object keep percentage

The header keep-% spinbox edits only the **current queue item**. Other queued objects keep their own percentages until you click **Generate**; the value shown at Generate time is snapshotted as the global percentage for the entire batch. Navigating the queue restores each item's slider value, and Retry uses that item's percentage.

## Launch

Windows and Linux are both supported (Maya 2020 Python 2.7 / Maya 2024 Python 3):

```python
# Maya 2024 / Python 3
p = "/path/to/GeoPicker/geopicker.py"
g = {"__name__": "__main__", "__file__": p}
exec(compile(open(p, encoding="utf-8").read(), p, "exec"), g)

# Maya 2020 / Python 2
execfile("/path/to/GeoPicker/geopicker.py")
```

Optional environment overrides: `GEOPICKER_ROOT`, `GEOPICKER_WORK_DIR`,
`GEOPICKER_MAYAPY`, `GEOPICKER_HYTHON`. If Houdini is not in a standard
install location, set `HFS` (Linux/macOS) or `GEOPICKER_HYTHON`.

## 1. Maya Python (`runner: mayapy`)

The framework exports the source mesh, starts `mayapy`, imports the FBX, then calls your `generate_simplified`.

```python
# plugins/my_reduce.py
# -*- coding: utf-8 -*-
import os
import maya.cmds as cmds
from geopicker import ensure_dir, as_text_path, safe_node_filename

PLUGIN_META = {
    "id": "my_reduce",
    "name": "My Reduce",
    "version": "1.0",
    "runner": "mayapy",
}

def generate_simplified(source_node, work_dir, options=None):
    options = options or {}
    pct = float(options.get("percentage", 50.0))
    work_dir = ensure_dir(as_text_path(work_dir))
    stem = options.get("_output_stem") or safe_node_filename(source_node)
    out = os.path.join(work_dir, u"%s_my_reduce.fbx" % stem)

    dup = cmds.duplicate(source_node, returnRootsOnly=True)[0]
    try:
        cmds.polyReduce(dup, percentage=100.0 - pct, version=1)
        if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
            cmds.loadPlugin("fbxmaya")
        cmds.select(dup, replace=True)
        cmds.file(out, force=True, type="FBX export", exportSelected=True)
        return out
    finally:
        if cmds.objExists(dup):
            cmds.delete(dup)

def is_available():
    return True
```

Reference: `plugins/maya_polyreduce.py`.

## 2. MEL (still via mayapy)

Wrap MEL from Python (place a `.mel` file next to the plugin if needed):

```python
# plugins/mel_reduce.py
# -*- coding: utf-8 -*-
import os
import maya.cmds as cmds
import maya.mel as mel
from geopicker import ensure_dir, as_text_path, safe_node_filename

PLUGIN_META = {
    "id": "mel_reduce",
    "name": "MEL Reduce",
    "runner": "mayapy",
}

def generate_simplified(source_node, work_dir, options=None):
    options = options or {}
    pct = float(options.get("percentage", 50.0))
    work_dir = ensure_dir(as_text_path(work_dir))
    stem = options.get("_output_stem") or safe_node_filename(source_node)
    out = os.path.join(work_dir, u"%s_mel_reduce.fbx" % stem)

    # Optional: source a sibling MEL file
    # mel_path = os.path.join(os.path.dirname(__file__), "my_reduce.mel")
    # mel.eval('source "%s";' % mel_path.replace("\\", "/"))

    dup = cmds.duplicate(source_node, returnRootsOnly=True)[0]
    try:
        cmds.select(dup, replace=True)
        # polyReduce percentage = faces to remove
        mel.eval("polyReduce -percentage %s;" % (100.0 - pct))
        if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
            cmds.loadPlugin("fbxmaya")
        cmds.select(dup, replace=True)
        cmds.file(out, force=True, type="FBX export", exportSelected=True)
        return out
    finally:
        if cmds.objExists(dup):
            cmds.delete(dup)
```

## 3. Houdini / other externals (`runner: external`)

Keep Maya I/O on the main thread; run heavy work in a subprocess so it can parallelize with mayapy.

Required:

1. `prepare_job(source_node, work_dir, options) -> job dict`
   - Main thread: export intermediates, write scripts
   - `job` must include `cmd` (list for `subprocess.Popen`)
   - Optional: `env`, `ok_token` (success marker in stdout)
2. `finalize_job(job) -> fbx_path`
   - After the subprocess exits, convert results to FBX on the main thread

```python
PLUGIN_META = {
    "id": "my_houdini",
    "name": "My Houdini",
    "runner": "external",
}

def prepare_job(source_node, work_dir, options=None):
    # 1) export OBJ / write hython script …
    return {
        "cmd": [hython, script_path],
        "env": env_dict,          # optional
        "ok_token": "HOUDINI_OK", # optional
        "out_fbx": out_fbx,
        # … other fields finalize needs
    }

def finalize_job(job):
    # 2) read result → FBX
    return job["out_fbx"]

def is_available():
    return os.path.isfile(hython)
```

Reference: `plugins/houdini_fbx.py` (hipnc: `resources/polyreduce.hipnc`).

## Debugging tips

1. Ship one plugin first and confirm `is_available()` is true.
2. In Maya run `execfile("/path/to/GeoPicker/geopicker.py")` and check Script Editor for `Loaded plugin: ...`.
3. On mayapy failure, the panel shows the worker error; also check `_jobs/*_result.json` under the work dir.
4. Work files live under the system temp folder: `GeoPicker_work` on Windows,
   `GeoPicker_work_<uid>` on Linux/macOS, or `GEOPICKER_WORK_DIR` if set.
