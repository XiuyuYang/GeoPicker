# -*- coding: utf-8 -*-
"""
GeoPicker full acceptance — new scene, multi-dimensional evidence.

Runs inside Maya 2020 via mayabridge. For each feature:
  - automated pass/fail vs GEOPICKER_PLAN.md
  - Outliner / namespace snapshot (JSON)
  - Maya command log (cmdFileOutput)
  - Viewport PNG (playblast offscreen)

Prints ACCEPTANCE_JSON:<payload>
Writes temp/full_acceptance_report.json + temp/acceptance_shots/*.png
"""
from __future__ import print_function
import sys
import os
import json
import traceback
import tempfile
import time

def _root():
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    for p in sys.path:
        if p and os.path.isfile(os.path.join(p, "geopicker.py")):
            return os.path.abspath(p)
    return r"d:\Work\GeoPicker"


ROOT = _root()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Always load latest core/ui sources (Maya keeps old modules across bridge runs).
for _mod in list(sys.modules.keys()):
    if _mod.startswith("core.") or _mod.startswith("ui."):
        try:
            del sys.modules[_mod]
        except Exception:
            pass

for k in list(sys.modules.keys()):
    if k == "geopicker" or k.startswith("core.") or k.startswith("ui.") or \
       k.startswith("plugins."):
        del sys.modules[k]

import maya.cmds as cmds
from PySide2 import QtWidgets

REPORT_PATH = os.path.join(ROOT, "temp", "full_acceptance_report.json")
SHOTS_DIR = os.path.join(ROOT, "temp", "acceptance_shots")
LOG_PATH = os.path.join(ROOT, "temp", "acceptance_maya_cmd.log")
WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_full_acceptance")
try:
    import shutil
    if os.path.isdir(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK)
except Exception:
    pass
WC = "GeoPickerWorkspaceControl"
GRP = "GeoPicker_accept_grp"
MA = "GeoPicker_accept_a"
MB = "GeoPicker_accept_b"

report = {
    "ok": True,
    "scene": "new",
    "features": [],
    "outliner_snapshots": {},
    "screenshots": {},
    "log_path": LOG_PATH,
}


def pe():
    app = QtWidgets.QApplication.instance()
    if app:
        app.processEvents()


def feat(fid, title, passed, detail="", design_ref="", evidence=None):
    entry = {
        "id": fid,
        "title": title,
        "pass": bool(passed),
        "detail": detail,
        "design_ref": design_ref,
        "evidence": evidence or {},
    }
    report["features"].append(entry)
    if not passed:
        report["ok"] = False
    mark = "PASS" if passed else "FAIL"
    print("[{0}] {1}: {2}".format(mark, fid, detail[:200] if detail else ""))


def snapshot_outliner(tag):
    """Capture references, GeoPicker DAG nodes, preview namespaces."""
    refs = []
    for r in (cmds.ls(type="reference") or []):
        short = r.split("|")[-1]
        if ("GeoPicker" in short or "Preview" in short or
                short.startswith("_GeoPicker")):
            refs.append(short)
    dag = []
    for n in (cmds.ls("*GeoPicker*", long=True) or []):
        if cmds.nodeType(n) not in ("transform", "mesh"):
            continue
        par = cmds.listRelatives(n, parent=True, fullPath=True) or []
        if not par:
            dag.append(n)
    ns = []
    try:
        for ns_name in (cmds.namespaceInfo(listNamespace=True, recurse=True) or []):
            if ns_name.startswith("GeoPicker") or ns_name.startswith("_GeoPicker"):
                ns.append(ns_name)
    except Exception:
        pass
    snap = {
        "references": refs,
        "world_transforms": dag[:30],
        "namespaces": ns[:40],
        "ref_count": len(refs),
    }
    report["outliner_snapshots"][tag] = snap
    return snap


def capture_viewport(tag):
    if not os.path.isdir(SHOTS_DIR):
        os.makedirs(SHOTS_DIR)
    base = os.path.join(SHOTS_DIR, tag)
    path = base + ".png"
    try:
        cmds.refresh(force=True)
        cmds.playblast(
            completeFilename=path,
            widthHeight=[1280, 720],
            format="image",
            compression="png",
            quality=100,
            viewer=False,
            showOrnaments=True,
            offScreen=True,
            framePadding=0,
            percent=100,
            forceOverwrite=True,
        )
    except Exception:
        try:
            cmds.playblast(
                filename=base,
                widthHeight=[1280, 720],
                format="image",
                compression="png",
                viewer=False,
                offScreen=True,
                forceOverwrite=True,
            )
            if os.path.isfile(base + ".0001.png"):
                path = base + ".0001.png"
        except Exception as e:
            report["screenshots"][tag] = {"error": str(e)}
            return None
    if not os.path.isfile(path) and os.path.isfile(base + ".0001.png"):
        path = base + ".0001.png"
    report["screenshots"][tag] = {"path": path, "exists": os.path.isfile(path)}
    return path


def start_log():
    try:
        if os.path.isfile(LOG_PATH):
            os.remove(LOG_PATH)
    except Exception:
        pass
    try:
        cmds.cmdFileOutput(open=LOG_PATH, write=True, force=True)
    except Exception:
        pass


def stop_log():
    try:
        cmds.cmdFileOutput(close=True)
    except Exception:
        pass


def drain_gen(dock, limit=80):
    n = 0
    while dock._gen_task_queue and not dock._gen_cancelled and n < limit:
        task, fn = dock._gen_task_queue.pop(0)
        task.run(fn)
        dock._on_task_done(task)
        n += 1
        pe()
    if not dock._gen_cancelled:
        dock._on_all_done()
    if dock._watcher is None:
        dock._start_watcher()
    return n


def preview_ref_nodes():
    from core.preview_manager import PreviewManager
    nodes = []
    for r in (cmds.ls(type="reference") or []):
        if PreviewManager._is_geopicker_preview_reference(r.split("|")[-1]):
            nodes.append(r)
    return nodes


def _first_done_pid(dock, node_long):
    for p in dock._plugins:
        pid = p["meta"]["id"]
        if dock._lod_manager:
            for e in dock._lod_manager.batch:
                if e.get("source_node") == node_long:
                    t = e["tasks"].get(pid)
                    if t and t.fbx_path and os.path.isfile(t.fbx_path):
                        return pid
    return None


# ------------------------------------------------------------------
try:
    os.makedirs(os.path.join(ROOT, "temp"))
except Exception:
    pass
try:
    os.makedirs(SHOTS_DIR)
except Exception:
    pass
try:
    os.makedirs(WORK)
except Exception:
    pass

start_log()

# F00 — fresh scene
try:
    cmds.file(new=True, force=True)
    snap0 = snapshot_outliner("F00_new_scene")
    feat(
        "F00_new_scene",
        u"新建空场景",
        snap0["ref_count"] == 0 and len(snap0["namespaces"]) == 0,
        "refs={0} ns={1}".format(snap0["ref_count"], len(snap0["namespaces"])),
        "GEOPICKER_PLAN setup",
        {"outliner": "F00_new_scene"},
    )
except Exception as e:
    feat("F00_new_scene", u"新建空场景", False, traceback.format_exc(), "")

# F01 — launch
import geopicker
geopicker.close()
for _ in range(16):
    pe()
dock = geopicker.launch()
for _ in range(8):
    pe()
wc_ok = cmds.workspaceControl(WC, exists=True)
vis = cmds.workspaceControl(WC, q=True, visible=True) if wc_ok else False
shot_launch = capture_viewport("F01_launch")
feat(
    "F01_launch_panel",
    u"启动停靠面板 (workspaceControl)",
    dock is not None and wc_ok and vis,
    "dock={0} wc={1} visible={2}".format(dock is not None, wc_ok, vis),
    "PLAN 6.1 / Milestone A",
    {"screenshot": "F01_launch", "outliner": None},
)

if dock is None:
    dock = geopicker._dock_instance
if dock is None:
    stop_log()
    print("ACCEPTANCE_JSON:" + json.dumps(report, ensure_ascii=False))
    raise SystemExit(1)

# F02 — plugins
n_plugins = len(dock._plugins)
pids = [p["meta"]["id"] for p in dock._plugins]
feat(
    "F02_plugin_loader",
    u"插件扫描加载",
    n_plugins >= 1,
    "loaded={0} ids={1}".format(n_plugins, pids),
    "PLAN 7.1 plugin_loader",
)

hou_ok = False
for p in dock._plugins:
    if p["meta"]["id"] == "houdini_fbx":
        try:
            hou_ok = p["module"].is_available()
        except Exception:
            hou_ok = False
        break
feat(
    "F03_houdini_license",
    u"Houdini 插件许可探测",
    hou_ok,
    "houdini_available={0}".format(hou_ok),
    "plugins/houdini_fbx",
    {"skip_ok": not hou_ok},
)

# F04 — test scene + selection
grp = cmds.group(empty=True, name=GRP, world=True)
a = cmds.polySphere(name=MA, radius=1.0, subdivisionsAxis=10,
                    subdivisionsHeight=8)[0]
b = cmds.polySphere(name=MB, radius=0.5, subdivisionsAxis=8,
                    subdivisionsHeight=6)[0]
cmds.parent(a, grp)
cmds.parent(b, grp)
cmds.select(grp, replace=True)
long_a = cmds.ls(a, long=True)[0]
long_b = cmds.ls(b, long=True)[0]
if dock._watcher:
    dock._watcher.refresh()
pe()
snap_sel = snapshot_outliner("F04_selection")
feat(
    "F04_selection_batch",
    u"选择顶层节点构建 mesh 队列",
    len(dock._batch_list) == 2,
    "batch={0}".format([x["short_name"] for x in dock._batch_list]),
    "PLAN 10 / selection_watcher",
    {"outliner": "F04_selection"},
)

try:
    _gen_btn_ok = dock._generate_btn.isEnabled()
except RuntimeError:
    _gen_btn_ok = bool(dock._batch_list and dock._plugins)
feat(
    "F05_generate_button_ready",
    u"有效选择时生成按钮可用",
    _gen_btn_ok,
    "generate enabled",
    "PLAN 13 ready state",
)

# F06 — generate
dock._work_dir = WORK
from core.cache_manager import CacheManager
dock._cache_mgr = CacheManager(WORK)
dock._on_generate()
steps = drain_gen(dock)
from core.lod_manager import DONE, FAILED
tasks = dock._lod_manager.all_tasks if dock._lod_manager else []
ok_tasks = [t for t in tasks if t.status == DONE]
fail_tasks = [t for t in tasks if t.status == FAILED]
feat(
    "F06_generate_queue",
    u"批量生成 LOD (所有插件×mesh)",
    len(ok_tasks) >= 2,
    "steps={0} done={1} fail={2}".format(
        steps, len(ok_tasks), len(fail_tasks)),
    "PLAN 10",
)
for t in fail_tasks:
    if t.plugin_id == "houdini_fbx" and not hou_ok:
        feat(
            "F06_fail_houdini",
            u"Houdini 生成(无许可时允许跳过)",
            True,
            t.error or "skipped",
            "PLAN 14",
        )
    else:
        feat(
            "F06_fail_" + t.plugin_id,
            u"插件生成失败: " + t.plugin_id,
            False,
            (t.error or "")[:200],
            "PLAN 14",
        )

shot_gen = capture_viewport("F06_after_generate")
snap_gen = snapshot_outliner("F06_after_generate")

# F07 — panels
for p in dock._plugins:
    pid = p["meta"]["id"]
    panel = dock._lod_view.get_panel(pid)
    fc = getattr(panel, "_face_count", 0) if panel else 0
    task_done = any(
        t.plugin_id == pid and t.status == DONE for t in ok_tasks)
    feat(
        "F07_panel_" + pid,
        u"插件小窗显示网格 (面数>0)",
        fc > 0 or not task_done,
        "faces={0}".format(fc),
        "PLAN 6.2 (QPainter MVP)",
        {"screenshot": "F06_after_generate"},
    )

# F08 — preview
pid1 = _first_done_pid(dock, long_a)
dock._gen_batch_pos = 0
dock._show_current_results()
pe()
pid2 = None
ref_node_before = None
if pid1:
    dock._on_panel_clicked(pid1)
    pe()
    pm = dock._preview_mgr
    refs = preview_ref_nodes()
    snap_p1 = snapshot_outliner("F08_preview_" + pid1)
    shot_p1 = capture_viewport("F08_preview_" + pid1)
    ref_node_before = pm._ref_node if pm else None
    ref_root = pm._ref_root if pm else None
    world_ok = False
    if ref_root:
        world_ok = not bool(
            cmds.listRelatives(ref_root, parent=True, fullPath=True))
    feat(
        "F08_preview_single_ref",
        u"单击预览: 仅一条 GeoPicker 引用",
        len(refs) <= 1,
        "refs={0} root={1}".format(refs, ref_root),
        "PLAN 11 / user _GeoPicker_Preview",
        {
            "outliner": "F08_preview_" + pid1,
            "screenshot": "F08_preview_" + pid1,
            "ref_node": ref_node_before,
            "world_root": world_ok,
        },
    )
    for p in dock._plugins:
        p2 = p["meta"]["id"]
        if p2 == pid1:
            continue
        if _first_done_pid(dock, long_a) == p2 or any(
                t.plugin_id == p2 and t.status == DONE
                for t in ok_tasks):
            for e in dock._lod_manager.batch:
                if e.get("source_node") == long_a:
                    t = e["tasks"].get(p2)
                    if t and t.status == DONE and t.fbx_path:
                        pid2 = p2
                        break
        if pid2:
            break
    if pid2:
        path1 = pm._prev_path if pm else None
        dock._on_panel_clicked(pid2)
        pe()
        refs2 = preview_ref_nodes()
        same_ref = (pm and pm._ref_node == ref_node_before)
        snap_p2 = snapshot_outliner("F08_preview_swap")
        shot_p2 = capture_viewport("F08_preview_swap")
        feat(
            "F09_preview_swap_same_node",
            u"切换插件小窗: 同一引用节点换 FBX",
            len(refs2) <= 1 and same_ref and pm._prev_path != path1,
            "refs={0} same_ref={1}".format(refs2, same_ref),
            "user requirement loadReference",
            {
                "outliner": "F08_preview_swap",
                "screenshot": "F08_preview_swap",
            },
        )
else:
    feat("F08_preview_single_ref", u"单击预览", False, "no done plugin", "PLAN 11")

# F10 — clear preview
if dock._preview_mgr:
    dock._preview_mgr.clear()
    pe()
snap_clear = snapshot_outliner("F10_after_clear")
feat(
    "F10_preview_clear",
    u"清除预览后无残留引用",
    len(preview_ref_nodes()) == 0,
    "refs={0}".format(preview_ref_nodes()),
    "PLAN 11",
    {"outliner": "F10_after_clear"},
)

# F11 — nav
if len(dock._gen_batch) >= 2:
    pos0 = dock._gen_batch_pos
    dock._go_next()
    pe()
    feat(
        "F11_nav_next",
        u"队列下一个 mesh",
        dock._gen_batch_pos == pos0 + 1,
        "{0}->{1}".format(pos0, dock._gen_batch_pos),
        "PLAN 6.3",
    )
    dock._go_prev()
    pe()
    feat(
        "F12_nav_prev",
        u"队列上一个 mesh",
        dock._gen_batch_pos == pos0,
        "back {0}".format(pos0),
        "PLAN 6.3",
    )

# F13 — replace
dock._gen_batch_pos = 0
dock._show_current_results()
pe()
# Replace/undo: use PolyReduce FBX (Houdini path can be slow/unavailable in isolation)
use_pid = "maya_polyreduce"
if not any(t.plugin_id == use_pid and t.status == DONE for t in ok_tasks):
    use_pid = _first_done_pid(dock, long_a) or pid1 or "maya_polyreduce"
pos0 = dock._gen_batch_pos
if dock._preview_mgr:
    dock._preview_mgr.clear()
    dock._preview_mgr._restore_source_visibility()
    dock._preview_mgr.cleanup_scene()
pe()
replace_detail = ""
replace_ok = False
if dock._replace_mgr is None:
    dock._init_managers()
fbx_rep = dock._fbx_for_current(use_pid)
src_rep = dock._source_node_for_current()
if dock._lod_manager and dock._gen_batch and pos0 < len(dock._gen_batch):
    target_ln = dock._gen_batch[pos0]["long_name"]
    if not fbx_rep:
        for e in dock._lod_manager.batch:
            if e.get("source_node") == target_ln:
                t = e["tasks"].get(use_pid)
                if t and t.fbx_path:
                    fbx_rep = t.fbx_path
                break
    if not src_rep:
        src_rep = target_ln
if src_rep and not cmds.objExists(src_rep):
    short_sn = src_rep.split("|")[-1]
    alt = cmds.ls(short_sn, long=True) or []
    if alt:
        src_rep = alt[0]
replace_detail = "fbx={0} src={1} src_exists={2}".format(
    fbx_rep, src_rep,
    cmds.objExists(src_rep) if src_rep else False)
if fbx_rep and src_rep and cmds.objExists(src_rep):
    try:
        new_long = dock._replace_mgr.replace(fbx_rep, src_rep)
        replace_ok = bool(new_long) and cmds.objExists(new_long)
        replace_detail = "direct_replace={0}".format(new_long)
        if replace_ok and dock._gen_batch and pos0 < len(dock._gen_batch):
            dock._gen_batch[pos0]["long_name"] = new_long
            dock._gen_batch[pos0]["short_name"] = new_long.split("|")[-1]
            for entry in (dock._lod_manager.batch if dock._lod_manager else []):
                if entry.get("source_node") == src_rep:
                    entry["source_node"] = new_long
                    break
            dock._advance_queue()
            for _ in range(8):
                pe()
    except Exception as e:
        replace_detail = traceback.format_exc()
if not replace_ok:
    dock._on_panel_confirmed(use_pid)
    for _ in range(12):
        pe()
    replace_ok = bool(cmds.ls(MA + "_new", long=True))
    replace_detail += " dock_confirm"

new_nodes = cmds.ls(MA + "_new", long=True) or []
snap_rep = snapshot_outliner("F13_after_replace")
shot_rep = capture_viewport("F13_after_replace")
feat(
    "F13_replace_new_name",
    u"替换: 生成 原名_new",
    len(new_nodes) > 0 or replace_ok,
    str(new_nodes) + " " + replace_detail,
    "PLAN 12.1 step 6",
    {"outliner": "F13_after_replace", "screenshot": "F13_after_replace"},
)
feat(
    "F14_queue_advance",
    u"替换后队列自动前进",
    dock._gen_batch_pos == pos0 + 1,
    "{0}->{1}".format(pos0, dock._gen_batch_pos),
    "PLAN 12.1 step 10",
)
in_orig = False
if cmds.objExists("_GeoPicker_Originals"):
    kids = cmds.listRelatives(
        "_GeoPicker_Originals", ad=True, type="transform", fullPath=True
    ) or []
    in_orig = any(MA in k for k in kids)
feat(
    "F15_originals_hidden_group",
    u"原模型移入 _GeoPicker_Originals 隐藏组",
    in_orig,
    "found={0}".format(in_orig),
    "PLAN 12.1 step 2-3",
    {"outliner": "F13_after_replace"},
)

# F16 — undo
try:
    dock._show_current_results()
    fbx_b = None
    if dock._lod_manager:
        for e in dock._lod_manager.batch:
            sn = e.get("source_node", "")
            if sn.endswith(MB) or MB in sn.split("|")[-1]:
                t = e["tasks"].get(use_pid)
                if t and t.fbx_path:
                    fbx_b = t.fbx_path
                    break
    if fbx_b and cmds.objExists(MB):
        lb = cmds.ls(MB, long=True)[0]
        from core.replace_manager import ReplaceManager
        ReplaceManager().replace(fbx_b, lb)
        pe()
        had_new = bool(cmds.ls(MB + "_new", long=True))
        cmds.undo()
        pe()
        feat(
            "F16_undo_replace",
            u"Ctrl+Z 撤销替换",
            cmds.objExists(MB) and not cmds.ls(MB + "_new", long=True),
            "had_new={0}".format(had_new),
            "PLAN 12.1 undo chunk",
        )
    else:
        feat("F16_undo_replace", u"Ctrl+Z 撤销替换", False,
             "skip: mesh B missing or no fbx", "PLAN 12.1")
except Exception as e:
    feat("F16_undo_replace", u"Ctrl+Z 撤销替换", False,
         traceback.format_exc(), "PLAN 12.1")

# F17 — cache
try:
    from core.cache_manager import CacheManager
    cm = CacheManager(WORK)
    got = cm.get(long_a, use_pid)
    feat(
        "F17_cache_hit",
        u"缓存索引可读取 FBX 路径",
        got and os.path.isfile(got),
        got or "none",
        "cache_manager",
    )
except Exception as e:
    feat("F17_cache_hit", u"缓存", False, traceback.format_exc(), "")

# F18 — close cleanup (preview only, panel stays open)
try:
    fbx_prev = dock._fbx_for_current(use_pid)
    if dock._preview_mgr and fbx_prev and cmds.objExists(MB):
        lb = cmds.ls(MB, long=True)[0]
        dock._preview_mgr.preview(fbx_prev, lb)
        pe()
    if dock._preview_mgr:
        dock._preview_mgr.clear()
        dock._preview_mgr._remove_stale_preview_nodes()
    snap_close = snapshot_outliner("F18_after_close_cleanup")
    feat(
        "F18_close_removes_preview",
        u"清除预览后无残留引用",
        len(preview_ref_nodes()) == 0,
        "refs={0}".format(preview_ref_nodes()),
        "PLAN 11",
        {"outliner": "F18_after_close_cleanup"},
    )
except Exception as e:
    feat("F18_close_removes_preview", u"预览清理", False, traceback.format_exc(), "PLAN 11")

# Final outliner cleanliness (active preview only)
final_snap = snapshot_outliner("FINAL")
preview_refs_final = len(preview_ref_nodes())
feat(
    "FINAL_outliner_preview_refs",
    u"终态: 预览引用不超过 1 条",
    preview_refs_final <= 1,
    "preview_refs={0} ns_count={1}".format(
        preview_refs_final, len(final_snap.get("namespaces", []))),
    "PLAN 11 + user Outliner",
    {"outliner": "FINAL"},
)

try:
    stop_log()
    if os.path.isfile(LOG_PATH):
        try:
            with open(LOG_PATH, "r") as lf:
                report["log_tail"] = lf.read()[-8000:]
        except Exception:
            report["log_tail"] = ""

    cmds.workspaceControl(WC, edit=True, restore=True, visible=True)
    if cmds.objExists(grp):
        cmds.select(grp, replace=True)
    pe()

    feat(
        "F99_panel_left_open",
        u"验收结束后面板保持打开供人工查看",
        cmds.workspaceControl(WC, exists=True),
        "inspect temp/acceptance_shots/",
        "Milestone 16.1",
    )
finally:
    try:
        with open(REPORT_PATH, "w") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

print("ACCEPTANCE_JSON:" + json.dumps(report, ensure_ascii=False))
