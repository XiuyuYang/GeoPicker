# -*- coding: utf-8 -*-
import sys
import os
import maya.cmds as cmds

# \u6587\u6863 = 文档  (unicode escape 避免 Python2 编码问题)
_ROOT = u"C:\\Users\\45556\\OneDrive\\\u6587\u6863\\Claude\\Projects\\GeoPicker"

if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# ---- 1. 杀掉所有旧 GeoPicker scriptJob ----
try:
    for _job_str in cmds.scriptJob(listJobs=True) or []:
        if "selection_watcher" in _job_str or "GeoPicker" in _job_str \
                or "SelectionWatcher" in _job_str:
            try:
                _job_id = int(_job_str.split(":")[0].strip())
                if cmds.scriptJob(exists=_job_id):
                    cmds.scriptJob(kill=_job_id, force=True)
                    print("[GeoPicker] Killed scriptJob: " + str(_job_id))
            except Exception:
                pass
except Exception:
    pass

# ---- 2. 清理旧 workspaceControl ----
for _name in ["GeoPicker", "GeoPickerWorkspaceControl",
              "GeoPickerWorkspaceControlWorkspaceControl"]:
    if cmds.workspaceControl(_name, exists=True):
        cmds.deleteUI(_name)
        print("[GeoPicker] Removed: " + _name)

# ---- 3. 删除旧 .pyc 文件，确保加载最新源码 ----
for _dirpath, _dirnames, _filenames in os.walk(_ROOT):
    for _fname in _filenames:
        if _fname.endswith(".pyc"):
            try:
                os.remove(os.path.join(_dirpath, _fname))
            except Exception:
                pass

# ---- 4. 强制重载所有模块 ----
for _mod in list(sys.modules.keys()):
    if _mod == "geopicker" or _mod.startswith("core.") or \
       _mod.startswith("ui.") or _mod.startswith("plugins."):
        del sys.modules[_mod]

# ---- 5. 启动 ----
import geopicker
geopicker.launch()
