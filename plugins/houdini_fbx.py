# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Houdini OBJ Reduction
========================================
Pipeline: Maya mesh -> OBJ -> Houdini polyReduce -> OBJ -> Maya mesh -> FBX.

Houdini's file SOP does not support FBX directly, so OBJ is used as the
intermediate format for the Houdini input/output steps.

hipnc structure (resources/polyreduce.hipnc):
  /obj/file1/file1          -- file SOP  (parm: file)
  /obj/file1/polyreduce1    -- polyreduce 2.0 (parm: percentage)
  /obj/file1/rop_geometry1  -- ROP Geometry  (parms: soppath, sopoutput)
  /obj/file1/OutPutMesh     -- null (final display/output SOP)

Requires:
  Houdini 21.0.631 at D:/Program Files/Side Effects Software/Houdini 21.0.631/
  A working hython license (run Houdini GUI once to activate Apprentice).
"""

import os
import sys
import subprocess
import maya.cmds as cmds

from geopicker import as_text_path, ensure_dir, restore_maya_selection, safe_node_filename

PLUGIN_META = {
    "id":      "houdini_fbx",
    "name":    "Houdini FBX Reduce",
    "version": "1.4",
    "author":  "GeoPicker",
    "runner":  "external",
}

HOUDINI_BIN = r"D:/Program Files/Side Effects Software/Houdini 21.0.631/bin"
HYTHON      = os.path.join(HOUDINI_BIN, "hython.exe")
DEFAULT_PCT = 20.0


def _tool_root():
    """Return the GeoPicker project root directory."""
    this = as_text_path(__file__)
    return os.path.dirname(os.path.dirname(os.path.abspath(this)))


def _hipnc_path():
    """Return the absolute path to resources/polyreduce.hipnc."""
    return os.path.join(_tool_root(), "resources", "polyreduce.hipnc")


def _houdini_env():
    """Build a subprocess environment that includes Houdini's bin directory."""
    env = os.environ.copy()
    hfs = os.path.dirname(HOUDINI_BIN)          # e.g. .../Houdini 21.0.631
    bin_dir = HOUDINI_BIN.replace("/", os.sep)
    # Prepend Houdini bin to PATH so DLLs are found
    path = env.get("PATH", "")
    if bin_dir not in path:
        env["PATH"] = bin_dir + os.pathsep + path
    env["HFS"] = hfs.replace("/", os.sep)
    return env


def _probe_hython_license():
    """Return True if hython can import hou (valid license)."""
    if not os.path.isfile(HYTHON):
        return False
    _NO_WINDOW = 0x08000000
    try:
        proc = subprocess.Popen(
            [HYTHON, "-c", "import hou"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_houdini_env(),
            creationflags=_NO_WINDOW,
        )
        out, err = proc.communicate()
    except Exception:
        return False
    if proc.returncode != 0:
        err_text = err.decode("utf-8", errors="replace") if err else ""
        if "license" in err_text.lower():
            print("[GeoPicker] Houdini: no valid license (hython)")
        return False
    return True


def is_available():
    """Return True only if hython, hipnc, and a working license are present."""
    if not os.path.isfile(HYTHON):
        print("[GeoPicker] Houdini hython not found: %s" % HYTHON)
        return False
    hip = _hipnc_path()
    if not os.path.isfile(hip):
        print("[GeoPicker] Houdini hipnc not found: %s" % hip)
        return False
    if not _probe_hython_license():
        return False
    return True


# ---------------------------------------------------------------------------
# Maya helpers
# ---------------------------------------------------------------------------

def _maya_to_obj(source_node, out_obj):
    """
    Duplicate source_node, export as OBJ, delete the duplicate.
    OBJ is the only format Houdini's file SOP can read reliably.

    The user's Maya selection is preserved across this call.
    """
    saved_sel = cmds.ls(selection=True, long=True) or []
    temp = None
    try:
        # Ensure the OBJ export plugin is loaded
        if not cmds.pluginInfo("objExport", query=True, loaded=True):
            cmds.loadPlugin("objExport")
        from geopicker import freeze_source_for_external_tool
        temp = freeze_source_for_external_tool(source_node)
        if not temp:
            return False
        cmds.select(temp, replace=True)
        cmds.file(
            out_obj,
            force=True,
            type="OBJexport",
            exportSelected=True,
            preserveReferences=False,
            options="groups=1;ptgroups=1;materials=0;smoothing=1;normals=1",
        )
        return os.path.isfile(out_obj)
    except Exception as e:
        cmds.warning("[GeoPicker] Houdini: OBJ export failed: %s" % e)
        return False
    finally:
        if temp and cmds.objExists(temp):
            try:
                cmds.delete(temp)
            except Exception:
                pass
        restore_maya_selection(saved_sel)


def _obj_to_fbx(obj_path, out_fbx):
    """Import OBJ into Maya, export selected geometry as FBX, then clean up.

    The user's Maya selection is preserved across this call.
    """
    saved_sel = cmds.ls(selection=True, long=True) or []
    try:
        if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
            cmds.loadPlugin("fbxmaya")
        # Suppress FBX export UI dialog
        try:
            import maya.mel as _mel
            _mel.eval("FBXExportShowUI -v false;")
        except Exception:
            pass
        before = set(cmds.ls(long=True))
        cmds.file(obj_path, i=True, type="OBJ",
                  mergeNamespacesOnClash=False)
        after  = set(cmds.ls(long=True))
        new_nodes      = list(after - before)
        new_transforms = [n for n in new_nodes
                          if cmds.nodeType(n) == "transform"]
        from geopicker import flatten_preview_export_root
        if new_transforms:
            flat = flatten_preview_export_root(new_transforms[0])
            new_transforms = [flat]
        cmds.select(new_transforms, replace=True)
        cmds.file(out_fbx, force=True, type="FBX export",
                  exportSelected=True, preserveReferences=False)
        if new_transforms:
            cmds.delete(new_transforms)
        return os.path.isfile(out_fbx)
    except Exception as e:
        cmds.warning("[GeoPicker] OBJ->FBX failed: %s" % e)
        return False
    finally:
        restore_maya_selection(saved_sel)


# ---------------------------------------------------------------------------
# Houdini script generation
# ---------------------------------------------------------------------------

def _quote(s):
    """Wrap a string in single quotes, escaping any embedded single quotes."""
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _make_hython_script(hip_path, obj_in_path, obj_out_path, pct):
    """
    Return Python source for hython that performs the polyReduce.

    Input and output are both OBJ:
      obj_in_path  -> Houdini file SOP reads this
      obj_out_path -> rop_geometry writes this
    """
    hip_q    = _quote(hip_path.replace("\\", "/"))
    obj_in_q = _quote(obj_in_path.replace("\\", "/"))
    obj_out_q = _quote(obj_out_path.replace("\\", "/"))
    pct_r    = repr(float(pct))

    return (
        "import hou, sys, os\n"
        "\n"
        "hou.hipFile.load({hip})\n"
        "\n"
        "# ---- locate /obj/file1 geometry network ----\n"
        "geo = hou.node('/obj/file1')\n"
        "if geo is None:\n"
        "    sys.stderr.write('ERROR: /obj/file1 not found in hipnc\\n')\n"
        "    sys.exit(1)\n"
        "\n"
        "# ---- file SOP: set OBJ input path ----\n"
        "file_sop = geo.node('file1')\n"
        "if file_sop is None:\n"
        "    sys.stderr.write('ERROR: file1 SOP not found\\n')\n"
        "    sys.exit(1)\n"
        "file_sop.parm('file').set({obj_in})\n"
        "\n"
        "# ---- polyReduce percentage ----\n"
        "pr = geo.node('polyreduce1')\n"
        "if pr is None:\n"
        "    sys.stderr.write('ERROR: polyreduce1 SOP not found\\n')\n"
        "    sys.exit(1)\n"
        "pr.parm('percentage').set({pct})\n"
        "\n"
        "# ---- ROP Geometry: set soppath (absolute) and output path ----\n"
        "rop = geo.node('rop_geometry1')\n"
        "if rop is None:\n"
        "    sys.stderr.write('ERROR: rop_geometry1 not found\\n')\n"
        "    sys.exit(1)\n"
        "rop.parm('soppath').set('/obj/file1/OutPutMesh')\n"
        "rop.parm('sopoutput').set({obj_out})\n"
        "rop.parm('mkpath').set(1)\n"
        "\n"
        "# Make sure output directory exists\n"
        "out_dir = os.path.dirname({obj_out})\n"
        "if out_dir and not os.path.isdir(out_dir):\n"
        "    os.makedirs(out_dir)\n"
        "\n"
        "rop.render()\n"
        "\n"
        "hou.hipFile.clear()\n"
        "\n"
        "if os.path.isfile({obj_out}):\n"
        "    print('HOUDINI_OK')\n"
        "else:\n"
        "    sys.stderr.write('ERROR: output OBJ was not created: ' + {obj_out} + '\\n')\n"
        "    sys.exit(1)\n"
    ).format(hip=hip_q, obj_in=obj_in_q, obj_out=obj_out_q, pct=pct_r)


# ---------------------------------------------------------------------------
# Main entry points (external runner: prepare → hython → finalize)
# ---------------------------------------------------------------------------

def prepare_job(source_node, work_dir, options=None):
    """
    Main-thread: export OBJ + write hython script.
    Returns a job dict for LodManager (cmd runs out-of-process).
    """
    if options is None:
        options = {}
    pct = float(options.get("percentage", DEFAULT_PCT))

    work_dir = ensure_dir(as_text_path(work_dir))
    safe = safe_node_filename(source_node)

    in_obj = os.path.join(work_dir, u"%s_hou_input.obj" % safe)
    obj_out = os.path.join(work_dir, u"%s_houdini.obj" % safe)
    out_fbx = os.path.join(work_dir, u"%s_houdini.fbx" % safe)
    tmp_py = os.path.join(work_dir, u"%s_houdini.py" % safe)

    if not _maya_to_obj(source_node, in_obj):
        raise RuntimeError("Houdini: failed to export source mesh to OBJ")

    hip = _hipnc_path()
    script = _make_hython_script(hip, in_obj, obj_out, pct)
    import codecs
    with codecs.open(tmp_py, "w", encoding="utf-8") as f:
        f.write(script)

    return {
        "cmd": [HYTHON, tmp_py],
        "env": _houdini_env(),
        "ok_token": "HOUDINI_OK",
        "obj_out": obj_out,
        "out_fbx": out_fbx,
        "cleanup": [
            in_obj,
            obj_out,
            tmp_py,
            in_obj.replace(".obj", ".mtl"),
        ],
    }


def finalize_job(job):
    """Main-thread: OBJ → FBX and cleanup intermediates."""
    obj_out = job.get("obj_out")
    out_fbx = job.get("out_fbx")
    if not obj_out or not os.path.isfile(obj_out):
        raise RuntimeError("Houdini: OBJ output not found: %s" % obj_out)
    if not _obj_to_fbx(obj_out, out_fbx):
        raise RuntimeError("Houdini: OBJ->FBX conversion failed")
    for f in job.get("cleanup") or []:
        try:
            if f and os.path.isfile(f):
                os.remove(f)
        except OSError:
            pass
    return out_fbx


def generate_simplified(source_node, work_dir, options=None):
    """Blocking fallback (prepare + hython + finalize)."""
    job = prepare_job(source_node, work_dir, options)
    _NO_WINDOW = 0x08000000
    try:
        proc = subprocess.Popen(
            job["cmd"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=job.get("env"),
            creationflags=_NO_WINDOW,
        )
        out, err = proc.communicate()
    except Exception as e:
        cmds.warning("[GeoPicker] Houdini: failed to launch hython: %s" % e)
        return None

    out_text = out.decode("utf-8", errors="replace") if out else ""
    err_text = err.decode("utf-8", errors="replace") if err else ""
    if proc.returncode != 0 or "HOUDINI_OK" not in out_text:
        cmds.warning(
            "[GeoPicker] Houdini: hython failed (exit %d).\nstdout: %s\nstderr: %s"
            % (proc.returncode, out_text[:600], err_text[:600])
        )
        return None
    try:
        return finalize_job(job)
    except Exception as e:
        cmds.warning("[GeoPicker] Houdini: finalize failed: %s" % e)
        return None


def cleanup(work_dir):
    if not os.path.isdir(work_dir):
        return
    for fname in os.listdir(work_dir):
        if "_houdini" in fname or "_hou_input" in fname:
            try:
                os.remove(os.path.join(work_dir, fname))
            except Exception:
                pass
