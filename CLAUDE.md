# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

GeoPicker is a Maya 2020 tool that batches simplifies high-poly meshes via swappable plugins. Each plugin produces an FBX, previewed in software-rendered 3D panels. Artists click to preview (cyan overlay in Maya viewport) or double-click to confirm replacement (integrated into Maya undo stack).

## Constraints

- **Keep it simple**: Always use the simplest code that works. No over-engineering, no speculative abstractions, no unnecessary frameworks or dependencies.
- **Maya 2020 + Python 2.7**: All code must be Python 2 compatible. Use `.format()` instead of f-strings, `unicode()` for unicode handling.
- **PySide2**: Qt bindings are PySide2.
- **Chinese paths**: Windows paths may contain Chinese characters. Use `sys.getfilesystemencoding()` encoding/decoding for file paths.
- **`.pyc` files present**: Compiled bytecode files exist in `core/`, `ui/`, `plugins/`. Clean them before testing.

## Key Commands

### Launch in Maya
```python
execfile(r'C:\Users\45556\Documents\maya\2020\scripts\geopicker_launch.py')
```

### Close in Maya
```python
import geopicker; geopicker.close()
```

`launch.py` does full cleanup: kills old scriptJobs, removes old workspaceControls, deletes `.pyc` files, and reloads all modules.

### Work files directory
Generated FBX files go to `tempfile.gettempdir()/GeoPicker_work` (not the `work/` directory in the plan).

## Maya Communication (SoftBridge)

SoftBridge is a socket-based bridge to Maya running on port 50012. The server must be started inside Maya by pasting `scripts/mayabridge_server.py` into the Script Editor and executing it. See "Bridge Server Setup" below for one-time setup.

All bridge scripts live in `scripts/` inside the project:

| Tool | Purpose |
|------|---------|
| `scripts/mayabridge_server.py` | SoftBridge server — runs inside Maya on port 50012 |
| `scripts/client.py` | Send arbitrary Maya Python code to the bridge |
| `scripts/screenshot_maya.py` | Capture the monitor containing Maya |

### Sending Commands to Maya

```bash
# Evaluate expression (returns data)
python scripts/client.py --cmd "cmds.ls(sl=True) or []"

# Execute statements (returns "OK")
python scripts/client.py --cmd "cmds.file(new=True, force=True)"
```

Or inline (no script needed):
```python
import socket, json
def maya(code):
    msg = code.strip() + '\n'
    s = socket.socket(); s.settimeout(15)
    s.connect(('127.0.0.1', 50012))
    s.sendall(msg.encode('utf-8'))
    data = b''
    while True:
        chunk = s.recv(4096); 
        if not chunk: break
        data += chunk
        if data.endswith(b'\n'): break
    s.close()
    return json.loads(data.decode('utf-8'))
```

### Screenshot Maya Window (Dual-Screen Support)

```bash
# Save to a temp path with no Chinese characters
python scripts/screenshot_maya.py C:/tmp/shot.png
```

Screenshots can be reviewed via the `Read` tool.

### Protocol Rules
- Use `eval` (default) when you need a return value
- Use `exec` when you need assignments or multi-step blocks
- Screenshots are saved as PNG — I can `Read` them directly to analyze UI
- All commands must be Python 2.7 compatible

### Bridge Server Setup (Run Once)

In Maya Script Editor (Python tab), paste and run `scripts/mayabridge_server.py`. It starts a background thread listening on port 50012. Verify:

```bash
python scripts/client.py --cmd "True"
```

## Architecture

### Module Structure
```
geopicker.py          # Entry: launch() / close(), wraps GeoPickerDock
launch.py             # Dev script: full cleanup + reload + launch
scripts/
  mayabridge_server.py  # SoftBridge server (run once in Maya Script Editor)
  client.py             # CLI bridge client
  screenshot_maya.py    # Dual-monitor screenshot tool (requires mss)
core/
  selection_watcher.py  # Maya scriptJob on SelectionChanged, builds batch list
  plugin_loader.py      # Dynamic plugin loading via imp.load_source(), validates interface
  lod_manager.py        # Serial generation queue (mesh x plugin), progress tracking
  replace_manager.py    # Mesh replacement in undo chunk, originals -> _GeoPicker_Originals
  preview_manager.py    # Maya file reference preview (cyan shader, non-selectable)
ui/
  dock.py               # GeoPickerDock (MayaQWidgetDockableMixin), main panel
  lod_view.py           # LodView (QScrollArea + FlowLayout), hosts PluginPanel widgets
  flow_layout.py        # Custom Qt layout: left-to-right with wrapping
  plugin_panel.py       # PluginPanel + MeshViewer (pure-Python QPainter 3D renderer)
plugins/
  maya_polyreduce.py    # Built-in plugin: Maya polyReduce at 50%
  houdini_fbx.py        # Pipeline plugin: Houdini polyReduce with hipnc + OBJ intermediate
```

### User Workflow

1. **Select**  — In the Maya Outliner, click a top-level node containing multiple child meshes.
2. **Generate**  — Click the **Generate** button. Every child mesh is processed by every plugin (serial queue).
3. **Review per mesh**  — The UI shows the current queue item with one small window per plugin.
4. **Preview (single-click)**  — Click any plugin window. A **file reference** of that plugin's FBX is loaded into the Maya viewport, tinted cyan and made non-selectable. **Only one preview reference exists at any time** — switching to another plugin swaps out the old reference and imports the new one.
5. **Replace (double-click)**  — Double-click to confirm. The preview reference is removed, the chosen FBX is imported as a permanent node (renamed `<original>_new`), the original is hidden under `_GeoPicker_Originals`, all wrapped in a Maya undo chunk. The queue auto-advances to the next mesh.
6. **Repeat**  — Until the queue is empty.

### Preview Reference Design

- Uses `cmds.file(reference=True)` — not import, not createNode.
- Only **one reference node** is ever alive in the scene.
- Clicking a different plugin panel replaces the reference: old reference is removed (`cmds.file(path, removeReference=True)`), new one is loaded.
- Preview models are cyan (shader override) and non-selectable (overrideDisplayType = 2/reference mode).
- Reference is cleared on tool close and before each replace.

### Core Implementation Flow

1. `SelectionWatcher` (scriptJob) detects selection change → builds `batch_list` of child mesh transforms from the selected top-level node.
2. User clicks "Generate" → `LodManager` builds task queue (mesh × plugins), runs serially.
3. Each completed task → `PluginPanel.load_fbx()` loads the FBX via temporary Maya import + OpenMaya 2 mesh extraction → `MeshViewer` renders via QPainter.
4. Click / double-click events are handled by `GeoPickerDock` → delegates to `PreviewManager` and `ReplaceManager`.

### Plugin Interface
Each `plugins/*.py` must define:
- `PLUGIN_META = {"id": str, "name": str, ...}`
- `generate_simplified(source_node, work_dir, options=None) -> str` (FBX path)
- Optional: `is_available() -> bool`, `cleanup(work_dir)`

### 3D Rendering
MeshViewer uses **pure-Python software rendering** (QPainter), NOT OpenGL. This was chosen because PySide2 QOpenGLWidget is unreliable in Maya 2020. It builds view/projection matrices in pure Python, uses painter's algorithm with back-to-back face sorting, and Newell method for face normals.

## Plugin Panels

- **Size**: 200×200 px per plugin panel.
- **Layout**: `FlowLayout` — left-to-right, wrapping when a full panel no longer fits. Last-row panels expand horizontally to fill remaining space.
- **Rendering**: Pure-Python QPainter (no OpenGL dependency).

## Implementation Status

All core modules and 2 plugins (Maya PolyReduce + Houdini FBX) are complete.
Close-time temp file cleanup is implemented in `dock.py` `closeEvent()`.
The `preview_manager.py` uses `cmds.file(removeReference=True)` exclusively (no broken `cmds.reference()` calls).
Plugin panels use proper encapsulation: `PluginPanel.reset()` and `LodView.get_panel()` replace private attribute access.

### Source Path

Primary dev checkout:
```
D:\Work\GeoPicker\
```

`launch.py` uses `os.path.dirname(__file__)` — no hardcoded path. Run inside Maya:
```python
execfile(r"D:\Work\GeoPicker\launch.py")   # Py2 Script Editor
```

Legacy OneDrive copy may still exist; prefer `D:\Work\GeoPicker` for git + smoke tests.

### Smoke Test

Requires Maya with `scripts/mayabridge_server.py` running (port 50012):
```bash
python scripts/run_smoke.py
```
verify: exit 0, `temp/smoke_report.json` has `"ok": true`.

### Design Compliance Test

Maps to `GEOPICKER_PLAN.md` (23 automated checks + documented deviations):
```bash
python scripts/run_design_verify.py
```
verify: exit 0, `temp/design_verify_report.json` has `"ok": true`.

### Release 1 Acceptance (full suite)

```bash
python scripts/run_smoke.py
python scripts/run_design_verify.py
python scripts/run_accept_e2e.py
```

Human checklist: see `ACCEPTANCE.md`.
