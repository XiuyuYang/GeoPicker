# -*- coding: utf-8 -*-
"""
GeoPicker design compliance verification — runs inside Maya 2020.

Maps checks to GEOPICKER_PLAN.md requirements.
Prints DESIGN_JSON:<payload> and writes temp/design_verify_report.json
"""
from __future__ import print_function
import sys
import os
import json
import traceback
import tempfile
import array

def _find_project_root():
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    for p in sys.path:
        if p and os.path.isfile(os.path.join(p, "geopicker.py")):
            return os.path.abspath(p)
    return r"d:\Work\GeoPicker"


ROOT = _find_project_root()
if isinstance(ROOT, bytes):
    ROOT = ROOT.decode(sys.getfilesystemencoding() or "mbcs")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for _mod in list(sys.modules.keys()):
    if _mod == "geopicker" or _mod.startswith("core.") or \
       _mod.startswith("ui.") or _mod.startswith("plugins."):
        del sys.modules[_mod]

import maya.cmds as cmds

REPORT_PATH = os.path.join(ROOT, "temp", "design_verify_report.json")
WORK_DIR = os.path.join(tempfile.gettempdir(), "GeoPicker_design_verify")
GRP = "GeoPicker_verify_grp"
MESH_A = "GeoPicker_verify_a"
MESH_B = "GeoPicker_verify_b"

report = {
    "ok": True,
    "root": ROOT,
    "requirements": [],
    "deviations": [],
    "summary": {"pass": 0, "fail": 0, "deviation": 0, "skip": 0},
}


def _count_summary():
    report["summary"] = {
        "pass": 0, "fail": 0, "skip": 0,
        "deviation": len(report["deviations"]),
    }
    for r in report["requirements"]:
        st = r.get("status")
        if st in report["summary"]:
            report["summary"][st] += 1
    report["ok"] = report["summary"]["fail"] == 0


def req(req_id, title, passed, detail="", status=None):
    """status: pass | fail | skip | deviation"""
    if status is None:
        status = "pass" if passed else "fail"
    report["requirements"].append({
        "id": req_id,
        "title": title,
        "status": status,
        "detail": detail,
    })


def deviation(dev_id, title, detail):
    report["deviations"].append({
        "id": dev_id,
        "title": title,
        "detail": detail,
    })
    report["summary"]["deviation"] += 1


def _cleanup_scene():
    for n in [GRP, MESH_A, MESH_B, "_GeoPicker_Originals",
              "_GeoPicker_Preview", "_GeoPickerPreviewShader"]:
        if cmds.objExists(n):
            try:
                cmds.delete(n)
            except Exception:
                pass
    # remove preview namespaces
    for ns in (cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or []):
        if "GeoPickerPreview" in ns or "GeoPickerImport" in ns:
            try:
                cmds.namespace(removeNamespace=ns, deleteNamespaceContent=True)
            except Exception:
                pass


def _setup_test_scene():
    _cleanup_scene()
    grp = cmds.group(empty=True, name=GRP, world=True)
    a = cmds.polySphere(name=MESH_A, radius=0.5, subdivisionsAxis=8,
                        subdivisionsHeight=6)[0]
    b = cmds.polySphere(name=MESH_B, radius=0.3, subdivisionsAxis=6,
                        subdivisionsHeight=4)[0]
    cmds.parent(a, grp)
    cmds.parent(b, grp)
    cmds.select(grp, replace=True)
    return grp, cmds.ls(a, long=True)[0], cmds.ls(b, long=True)[0]


def _plugin_by_id(plugins, pid):
    for p in plugins:
        if p["meta"].get("id") == pid:
            return p
    return None


def _is_reference_node(node):
    try:
        return bool(cmds.referenceQuery(node, isNodeReferenced=True))
    except Exception:
        return False


def _override_display_type(node):
    try:
        return cmds.getAttr("{0}.overrideDisplayType".format(node))
    except Exception:
        return None


try:
    os.makedirs(os.path.join(ROOT, "temp"))
except Exception:
    pass
try:
    os.makedirs(WORK_DIR)
except Exception:
    pass

# ------------------------------------------------------------------
# Environment
# ------------------------------------------------------------------
try:
    ver = cmds.about(version=True)
    req("R01", u"Maya 2020", str(ver) == "2020", "version={0}".format(ver))
except Exception as e:
    req("R01", u"Maya 2020", False, traceback.format_exc())

# ------------------------------------------------------------------
# Plugins
# ------------------------------------------------------------------
plugins = []
try:
    from core.plugin_loader import load_plugins
    plugins = load_plugins(os.path.join(ROOT, "plugins"))
    req("R02", u"插件加载 >= 2", len(plugins) >= 2,
        "count={0}".format(len(plugins)))
except Exception as e:
    req("R02", u"插件加载 >= 2", False, traceback.format_exc())

poly_p = _plugin_by_id(plugins, "maya_polyreduce")
houdini_p = _plugin_by_id(plugins, "houdini_fbx")
req("R03", u"内置 Maya PolyReduce 插件", poly_p is not None, "")
req("R04", u"外部 Houdini FBX 插件存在", houdini_p is not None, "")

if houdini_p and hasattr(houdini_p["module"], "is_available"):
    try:
        houdini_ok = houdini_p["module"].is_available()
        if houdini_ok:
            req("R05", u"Houdini 插件当前可用", True, "is_available=True")
        else:
            req("R05", u"Houdini 插件当前可用", True,
                "is_available=False (环境无 Houdini，设计允许跳过)",
                status="skip")
    except Exception as e:
        req("R05", u"Houdini 插件当前可用", False, str(e))
else:
    req("R05", u"Houdini 插件当前可用", True, "no is_available()", status="skip")

# ------------------------------------------------------------------
# Selection batch (top-level group -> child meshes)
# ------------------------------------------------------------------
grp_long = mesh_a = mesh_b = None
try:
    grp_long, mesh_a, mesh_b = _setup_test_scene()
    from core.selection_watcher import SelectionWatcher
    captured = []

    def _cb(batch, msg):
        captured.append((list(batch), msg))

    w = SelectionWatcher(_cb)
    w.refresh()
    batch = w.batch_list
    names = [b["short_name"] for b in batch]
    order_ok = len(batch) == 2 and MESH_A in names and MESH_B in names
    req("R06", u"顶层组收集子 mesh 队列", order_ok,
        "batch={0}".format(names))
    w.stop()
except Exception as e:
    req("R06", u"顶层组收集子 mesh 队列", False, traceback.format_exc())

# ------------------------------------------------------------------
# Generation: mesh x plugin -> FBX (serial LodManager)
# ------------------------------------------------------------------
fbx_a = fbx_b = None
try:
    from core.lod_manager import LodManager, DONE
    batch_list = [
        {"long_name": mesh_a, "short_name": MESH_A},
        {"long_name": mesh_b, "short_name": MESH_B},
    ]
    # Only maya_polyreduce for speed/reliability in CI-like verify
    run_plugins = [poly_p] if poly_p else []
    mgr = LodManager(WORK_DIR)
    mgr.build(batch_list, run_plugins, options={"percentage": 50.0})
    req("R07", u"队列任务数 = mesh数 x 插件数",
        mgr.total_count == 2 * len(run_plugins),
        "total={0}".format(mgr.total_count))
    mgr.run()
    tasks = mgr.all_tasks
    all_done = all(t.status == DONE for t in tasks)
    fbx_a = tasks[0].fbx_path if tasks else None
    fbx_b = tasks[1].fbx_path if len(tasks) > 1 else None
    req("R08", u"串行生成全部成功", all_done,
        "; ".join(["{0}:{1}".format(t.plugin_id, t.status) for t in tasks]))
    req("R09", u"输出 FBX 文件存在",
        fbx_a and os.path.isfile(fbx_a) and fbx_b and os.path.isfile(fbx_b),
        "a={0} b={1}".format(fbx_a, fbx_b))
except Exception as e:
    req("R08", u"串行生成全部成功", False, traceback.format_exc())
    req("R09", u"输出 FBX 文件存在", False, "skipped")

# ------------------------------------------------------------------
# Panel FBX load (mesh data for small window)
# ------------------------------------------------------------------
if fbx_a:
    try:
        from ui.plugin_panel import load_fbx_mesh, PluginPanel, PANEL_HEIGHT, PANEL_MIN_W
        pos, nrm, faces, _ = load_fbx_mesh(fbx_a)
        vcount = len(pos) // 3 if pos else 0
        req("R10", u"小窗 FBX 网格提取", vcount > 0 and faces and len(faces) > 0,
            "verts={0} faces={1}".format(vcount, len(faces)))
        # UI spec deviations (informational)
        if PANEL_HEIGHT != 300:
            deviation("D01", u"小窗高度", "设计 300px，实现 {0}px".format(PANEL_HEIGHT))
        if PANEL_MIN_W != 200:
            deviation("D02", u"小窗最小宽度", "设计 200px，实现 {0}px".format(PANEL_MIN_W))
        deviation("D03", u"渲染技术",
                    "设计 QOpenGLWidget+FBX SDK；实现 QPainter 软件渲染（Maya2020 兼容）")
    except Exception as e:
        req("R10", u"小窗 FBX 网格提取", False, traceback.format_exc())
else:
    req("R10", u"小窗 FBX 网格提取", False, "no fbx", status="skip")

# ------------------------------------------------------------------
# Preview: reference + cyan + non-selectable
# ------------------------------------------------------------------
if fbx_a and mesh_a:
    try:
        from core.preview_manager import PreviewManager
        pm = PreviewManager()
        pm.preview(fbx_a, mesh_a)
        ref_root = pm._ref_root
        is_ref = ref_root and _is_reference_node(ref_root)
        odt = _override_display_type(ref_root) if ref_root else None
        non_sel = (odt == 2)
        # Cyan shader on mesh
        cyan_ok = False
        if ref_root:
            meshes = cmds.listRelatives(ref_root, allDescendents=True,
                                        type="mesh", fullPath=True) or []
            if meshes:
                sg = cmds.listConnections(meshes[0], type="shadingEngine") or []
                cyan_ok = "_GeoPickerPreviewSG" in str(sg)
        pm.clear()
        cleared = pm._ref_root is None
        req("R11", u"预览使用 file reference", is_ref,
            "ref_root={0}".format(ref_root))
        req("R12", u"预览天蓝色材质", cyan_ok, "shader SG check")
        req("R13", u"预览不可选 (overrideDisplayType=2)", non_sel,
            "odt={0}".format(odt))
        req("R14", u"预览清除后无残留", cleared and not pm._prev_path, "")
    except Exception as e:
        req("R11", u"预览使用 file reference", False, traceback.format_exc())
        req("R12", u"预览天蓝色材质", False, "skipped")
        req("R13", u"预览不可选", False, "skipped")
        req("R14", u"预览清除后无残留", False, "skipped")
else:
    for rid, title in [
        ("R11", u"预览使用 file reference"),
        ("R12", u"预览天蓝色材质"),
        ("R13", u"预览不可选"),
        ("R14", u"预览清除后无残留"),
    ]:
        req(rid, title, False, "no fbx", status="skip")

# ------------------------------------------------------------------
# Replace: _new naming, originals group, transform
# ------------------------------------------------------------------
if fbx_a and mesh_a:
    try:
        from core.replace_manager import ReplaceManager
        # Fresh mesh_a after preview may have visibility off — restore
        if cmds.objExists(mesh_a):
            try:
                cmds.setAttr("{0}.visibility".format(mesh_a), True)
            except Exception:
                pass
        rm = ReplaceManager()
        parent_before = cmds.listRelatives(mesh_a, parent=True, fullPath=True)
        parent_before = parent_before[0] if parent_before else None
        t_before = cmds.xform(mesh_a, q=True, ws=True, t=True)
        new_node = rm.replace(fbx_a, mesh_a)
        short_new = MESH_A + "_new"
        name_ok = new_node and new_node.split("|")[-1] == short_new
        orig_grp = "_GeoPicker_Originals"
        in_orig = False
        orig_hidden = False
        if cmds.objExists(orig_grp):
            kids = cmds.listRelatives(orig_grp, allDescendents=True,
                                      type="transform", fullPath=True) or []
            in_orig = any(MESH_A in k for k in kids)
            try:
                orig_hidden = not bool(cmds.getAttr("{0}.visibility".format(orig_grp)))
            except Exception:
                pass
        parent_after = cmds.listRelatives(new_node, parent=True, fullPath=True)
        parent_after = parent_after[0] if parent_after else None
        parent_ok = parent_before == parent_after
        t_after = cmds.xform(new_node, q=True, ws=True, t=True)
        tol = 0.01
        xform_ok = all(abs(t_before[i] - t_after[i]) < tol for i in range(3))
        req("R15", u"替换节点命名为 <原名>_new", name_ok,
            "new={0}".format(new_node))
        req("R16", u"原模型移入 _GeoPicker_Originals 隐藏组",
            in_orig and orig_hidden, "in_orig={0} hidden={1}".format(in_orig, orig_hidden))
        req("R17", u"替换后保持父级与位移", parent_ok and xform_ok,
            "parent {0}->{1}".format(parent_before, parent_after))

        # Undo restores replacement
        cmds.undo()
        undo_new_gone = not cmds.objExists(new_node) if new_node else True
        undo_orig_back = cmds.objExists(mesh_a)
        undo_vis = False
        if undo_orig_back:
            try:
                undo_vis = bool(cmds.getAttr("{0}.visibility".format(mesh_a)))
            except Exception:
                pass
        req("R18", u"Ctrl+Z 撤销替换 (undo chunk)", undo_new_gone and undo_orig_back and undo_vis,
            "new_gone={0} orig={1} vis={2}".format(
                undo_new_gone, undo_orig_back, undo_vis))
    except Exception as e:
        req("R15", u"替换节点命名", False, traceback.format_exc())
        req("R16", u"原模型隐藏分组", False, "skipped")
        req("R17", u"替换后保持父级与位移", False, "skipped")
        req("R18", u"撤销替换", False, "skipped")
else:
    for rid, title in [
        ("R15", u"替换节点命名为 <原名>_new"),
        ("R16", u"原模型移入 _GeoPicker_Originals"),
        ("R17", u"替换后保持父级与位移"),
        ("R18", u"Ctrl+Z 撤销替换"),
    ]:
        req(rid, title, False, "no fbx", status="skip")

# ------------------------------------------------------------------
# Dock UI structure (no full Qt generate pump)
# ------------------------------------------------------------------
try:
    from ui.dock import GeoPickerDock
    from PySide2.QtGui import QCloseEvent
    dock = GeoPickerDock()
    has_gen = hasattr(dock, "_generate_btn")
    has_prev = hasattr(dock, "_prev_btn") and hasattr(dock, "_next_btn")
    has_lod = hasattr(dock, "_lod_view")
    panel_n = len(dock._lod_view._panels) if has_lod else 0
    req("R19", u"停靠面板含「生成」按钮", has_gen, "")
    req("R20", u"停靠面板含上/下一个导航", has_prev, "")
    req("R21", u"每插件一个小窗 (panel 数=插件数)",
        panel_n == len(plugins), "panels={0} plugins={1}".format(
            panel_n, len(plugins)))
    # close cleanup
    if fbx_b and mesh_b and cmds.objExists(mesh_b):
        try:
            dock._preview_mgr.preview(fbx_b, mesh_b)
        except Exception:
            pass
    dock.closeEvent(QCloseEvent())
    watcher_stopped = dock._watcher is None or dock._watcher._job_id is None
    req("R22", u"关闭时清理预览与 scriptJob", watcher_stopped, "")
    dock.deleteLater()
except Exception as e:
    req("R19", u"停靠面板 UI", False, traceback.format_exc())
    req("R20", u"导航按钮", False, "skipped")
    req("R21", u"插件小窗数量", False, "skipped")
    req("R22", u"关闭清理", False, "skipped")

# ------------------------------------------------------------------
# Non-blocking generation design (code inspection)
# ------------------------------------------------------------------
try:
    import inspect
    from ui import dock as dock_mod
    src = inspect.getsource(dock_mod.GeoPickerDock._on_generate)
    has_deferred = "evalDeferred" in src and "_gen_task_queue" in src
    req("R23", u"生成不阻塞 UI (evalDeferred 队列)", has_deferred, "")
except Exception as e:
    req("R23", u"生成不阻塞 UI", False, str(e))

_cleanup_scene()
_count_summary()

try:
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
except Exception:
    pass

print("DESIGN_JSON:" + json.dumps(report, ensure_ascii=False))
