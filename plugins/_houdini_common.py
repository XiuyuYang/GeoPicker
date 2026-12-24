# -*- coding: utf-8 -*-
"""
Shared helpers for GeoPicker Houdini external plugins.

Pipeline: Maya mesh -> OBJ -> hython (resources/polyreduce.hipnc) -> OBJ -> FBX.
Each plugin gets a unique temp-file tag so parallel Houdini jobs never collide.
"""
from __future__ import print_function

import codecs
import os
import subprocess

import maya.cmds as cmds

from geopicker import (
    as_native_str,
    as_text_path,
    ensure_dir,
    is_executable_file,
    normalize_path,
    restore_maya_selection,
    safe_node_filename,
)

try:
    _TEXT = unicode  # noqa: F821
except NameError:
    _TEXT = str

DEFAULT_PCT = 20.0
_NO_WINDOW = 0x08000000
_LICENSE_CACHE = {}
_WIN_DEFAULT_HYTHON = (
    r"D:/Program Files/Side Effects Software/Houdini 21.0.631/bin/hython.exe"
)


def _env_key(env, name):
    if name in env:
        return name
    target = name.upper()
    for key in env.keys():
        if key.upper() == target:
            return key
    return None


def _hython_exe_name():
    return "hython.exe" if os.name == "nt" else "hython"


def _hython_candidates():
    candidates = []
    seen = set()
    exe_name = _hython_exe_name()

    def add(path, require_exists=False):
        if not path:
            return
        try:
            path = os.path.abspath(os.path.expanduser(as_text_path(path)))
        except Exception:
            return
        if require_exists and not is_executable_file(path):
            return
        key = normalize_path(path)
        if key in seen:
            return
        seen.add(key)
        candidates.append(path)

    def add_location(value):
        if not value:
            return
        try:
            p = os.path.abspath(os.path.expanduser(as_text_path(value)))
        except Exception:
            return
        if os.path.isdir(p):
            if os.path.basename(p).lower() == "bin":
                add(os.path.join(p, exe_name))
            else:
                add(os.path.join(p, "bin", exe_name))
        else:
            add(p)

    override = os.environ.get("GEOPICKER_HYTHON")
    if override:
        try:
            p = os.path.abspath(os.path.expanduser(as_text_path(override)))
            if os.path.isdir(p):
                if os.path.basename(p).lower() == "bin":
                    add(os.path.join(p, exe_name), require_exists=True)
                else:
                    add(os.path.join(p, "bin", exe_name), require_exists=True)
            else:
                add(p)
        except Exception:
            pass

    for envname in ("HFS", "HOUDINI_LOCATION", "HOUDINI_BIN"):
        add_location(os.environ.get(envname))

    path_key = _env_key(os.environ, "PATH")
    path_val = os.environ.get(path_key, "") if path_key else ""
    for directory in path_val.split(os.pathsep):
        if not directory:
            continue
        cand = os.path.join(directory, exe_name)
        if is_executable_file(cand):
            add(cand)

    if os.name == "nt":
        roots = []
        for envname in ("ProgramFiles", "ProgramFiles(x86)"):
            val = os.environ.get(envname)
            if val:
                roots.append(os.path.join(val, "Side Effects Software"))
        roots.extend([
            r"C:\Program Files\Side Effects Software",
            r"D:\Program Files\Side Effects Software",
        ])
        for root in roots:
            if not os.path.isdir(root):
                continue
            try:
                names = sorted(os.listdir(root), reverse=True)
            except Exception:
                continue
            for name in names:
                if name.lower().startswith("houdini"):
                    add(os.path.join(root, name, "bin", exe_name))
        add(_WIN_DEFAULT_HYTHON)
    else:
        roots = ["/opt", "/usr/local", "/usr/local/Side Effects Software"]
        for root in roots:
            if not os.path.isdir(root):
                continue
            try:
                names = sorted(os.listdir(root), reverse=True)
            except Exception:
                continue
            for name in names:
                low = name.lower()
                if not (low.startswith("hfs") or low.startswith("houdini")
                        or low in ("sidefx", "sideeffects")):
                    continue
                entry = os.path.join(root, name)
                if not os.path.isdir(entry):
                    continue
                if low in ("sidefx", "sideeffects"):
                    try:
                        subnames = sorted(os.listdir(entry), reverse=True)
                    except Exception:
                        subnames = []
                    for sub in subnames:
                        if (sub.lower().startswith("hfs")
                                or sub.lower().startswith("houdini")):
                            add(os.path.join(entry, sub, "bin", exe_name))
                else:
                    add(os.path.join(entry, "bin", exe_name))
        add("/opt/hfs/bin/hython")
    return candidates


def _find_hython():
    for path in _hython_candidates():
        if is_executable_file(path):
            return path
    return None


def _fallback_hython():
    override = os.environ.get("GEOPICKER_HYTHON")
    if override:
        try:
            p = os.path.abspath(os.path.expanduser(as_text_path(override)))
            exe = _hython_exe_name()
            if os.path.isdir(p):
                if os.path.basename(p).lower() == "bin":
                    return os.path.join(p, exe)
                return os.path.join(p, "bin", exe)
            return p
        except Exception:
            pass
    for envname in ("HFS", "HOUDINI_LOCATION", "HOUDINI_BIN"):
        val = os.environ.get(envname)
        if val:
            try:
                p = os.path.abspath(os.path.expanduser(as_text_path(val)))
                if os.path.basename(p).lower() == "bin":
                    return os.path.join(p, _hython_exe_name())
                return os.path.join(p, "bin", _hython_exe_name())
            except Exception:
                pass
    if os.name == "nt":
        return os.path.abspath(_WIN_DEFAULT_HYTHON)
    return "/opt/hfs/bin/hython"


_resolved_hython = _find_hython()
HYTHON = as_native_str(_resolved_hython or _fallback_hython())
HOUDINI_BIN = as_native_str(os.path.dirname(HYTHON))


def tool_root():
    this = as_text_path(__file__)
    return os.path.dirname(os.path.dirname(os.path.abspath(this)))


def hipnc_path():
    return os.path.join(tool_root(), "resources", "polyreduce.hipnc")


def _resolved_bin_dir():
    if HYTHON:
        try:
            return os.path.dirname(os.path.abspath(as_text_path(HYTHON)))
        except Exception:
            pass
    if HOUDINI_BIN:
        try:
            return os.path.abspath(as_text_path(HOUDINI_BIN))
        except Exception:
            pass
    return ""


def houdini_env():
    env = os.environ.copy()
    bin_dir = _resolved_bin_dir()
    if not bin_dir:
        return env
    hfs = os.path.dirname(bin_dir)
    path_key = _env_key(env, "PATH") or "PATH"
    old_path = env.get(path_key) or ""
    parts = [p for p in old_path.split(os.pathsep) if p]
    norm_bin = normalize_path(bin_dir)
    if not any(normalize_path(p) == norm_bin for p in parts):
        parts.insert(0, bin_dir)
    bin_native = as_native_str(bin_dir)
    parts = [as_native_str(p) for p in parts]
    env[path_key] = os.pathsep.join(parts) if parts else bin_native
    if hfs:
        env[_env_key(env, "HFS") or "HFS"] = as_native_str(hfs)
    return env


def probe_hython_license():
    hython = HYTHON
    if hython in _LICENSE_CACHE:
        return _LICENSE_CACHE[hython]
    if not is_executable_file(hython):
        _LICENSE_CACHE[hython] = False
        return False
    try:
        kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "env": houdini_env(),
        }
        if os.name == "nt":
            kwargs["creationflags"] = _NO_WINDOW
        proc = subprocess.Popen(
            [as_native_str(hython), "-c", "import hou"], **kwargs
        )
        out, err = proc.communicate()
    except Exception:
        _LICENSE_CACHE[hython] = False
        return False
    if proc.returncode != 0:
        err_text = err.decode("utf-8", errors="replace") if err else ""
        if "license" in err_text.lower():
            print("[GeoPicker] Houdini: no valid license (hython)")
        _LICENSE_CACHE[hython] = False
        return False
    _LICENSE_CACHE[hython] = True
    return True


def is_available():
    if not is_executable_file(HYTHON):
        print("[GeoPicker] Houdini hython not found: %s" % HYTHON)
        return False
    hip = hipnc_path()
    if not os.path.isfile(hip):
        print("[GeoPicker] Houdini hipnc not found: %s" % hip)
        return False
    return probe_hython_license()


def _tag_suffixes(tag):
    if tag == "houdini":
        return (
            u"_hou_input.obj",
            u"_houdini.obj",
            u"_houdini.fbx",
            u"_houdini.py",
            u"_hou_input.mtl",
        )
    return (
        u"_hou_{0}_input.obj".format(tag),
        u"_{0}.obj".format(tag),
        u"_{0}.fbx".format(tag),
        u"_{0}.py".format(tag),
        u"_hou_{0}_input.mtl".format(tag),
    )


def _maya_to_obj(source_node, out_obj):
    saved_sel = cmds.ls(selection=True, long=True) or []
    temp = None
    try:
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
    saved_sel = cmds.ls(selection=True, long=True) or []
    try:
        if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
            cmds.loadPlugin("fbxmaya")
        try:
            import maya.mel as _mel
            _mel.eval("FBXExportShowUI -v false;")
        except Exception:
            pass
        before = set(cmds.ls(long=True))
        cmds.file(obj_path, i=True, type="OBJ", mergeNamespacesOnClash=False)
        after = set(cmds.ls(long=True))
        new_nodes = list(after - before)
        new_transforms = [
            n for n in new_nodes if cmds.nodeType(n) == "transform"
        ]
        from geopicker import flatten_preview_export_root
        if new_transforms:
            flat = flatten_preview_export_root(new_transforms[0])
            new_transforms = [flat]
        cmds.select(new_transforms, replace=True)
        cmds.file(
            out_fbx,
            force=True,
            type="FBX export",
            exportSelected=True,
            preserveReferences=False,
        )
        try:
            from geopicker import write_viewer_mesh_cache_from_nodes
            write_viewer_mesh_cache_from_nodes(out_fbx, new_transforms)
        except Exception:
            pass
        if new_transforms:
            cmds.delete(new_transforms)
        return os.path.isfile(out_fbx)
    except Exception as e:
        cmds.warning("[GeoPicker] OBJ->FBX failed: %s" % e)
        return False
    finally:
        restore_maya_selection(saved_sel)


def _quote(s):
    s = as_text_path(s)
    return _TEXT("'") + s.replace(u"\\", u"\\\\").replace(u"'", u"\\'") + _TEXT("'")


def _parm_assignments(pct, settings):
    params = {"target": 0, "percentage": float(pct)}
    if settings:
        params.update(settings)
    lines = []
    for name in sorted(params.keys()):
        value = params[name]
        if isinstance(value, bool):
            value = 1 if value else 0
        lines.append("pr.parm('%s').set(%r)\n" % (name, value))
    return "".join(lines)


def make_hython_script(hip_path, obj_in_path, obj_out_path, pct, settings=None):
    hip_q = _quote(hip_path.replace("\\", "/"))
    obj_in_q = _quote(obj_in_path.replace("\\", "/"))
    obj_out_q = _quote(obj_out_path.replace("\\", "/"))
    params_src = _parm_assignments(pct, settings)

    return _TEXT(
        "# -*- coding: utf-8 -*-\n"
        "import hou, sys, os\n"
        "\n"
        "hou.hipFile.load({hip})\n"
        "\n"
        "geo = hou.node('/obj/file1')\n"
        "if geo is None:\n"
        "    sys.stderr.write('ERROR: /obj/file1 not found in hipnc\\n')\n"
        "    sys.exit(1)\n"
        "\n"
        "file_sop = geo.node('file1')\n"
        "if file_sop is None:\n"
        "    sys.stderr.write('ERROR: file1 SOP not found\\n')\n"
        "    sys.exit(1)\n"
        "file_sop.parm('file').set({obj_in})\n"
        "\n"
        "pr = geo.node('polyreduce1')\n"
        "if pr is None:\n"
        "    sys.stderr.write('ERROR: polyreduce1 SOP not found\\n')\n"
        "    sys.exit(1)\n"
        "{params}"
        "\n"
        "rop = geo.node('rop_geometry1')\n"
        "if rop is None:\n"
        "    sys.stderr.write('ERROR: rop_geometry1 not found\\n')\n"
        "    sys.exit(1)\n"
        "rop.parm('soppath').set('/obj/file1/OutPutMesh')\n"
        "rop.parm('sopoutput').set({obj_out})\n"
        "rop.parm('mkpath').set(1)\n"
        "\n"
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
    ).format(
        hip=hip_q,
        obj_in=obj_in_q,
        obj_out=obj_out_q,
        params=params_src,
    )


def prepare_job(source_node, work_dir, options=None, tag="houdini",
                settings=None):
    if options is None:
        options = {}
    try:
        pct = float(options.get("percentage", DEFAULT_PCT))
    except Exception:
        pct = DEFAULT_PCT
    pct = max(0.0, min(100.0, pct))

    hython = HYTHON
    if not is_executable_file(hython):
        raise RuntimeError("Houdini hython not found: %s" % hython)

    work_dir = ensure_dir(as_text_path(work_dir))
    stem = options.get("_output_stem") or safe_node_filename(source_node)
    in_suffix, out_suffix, fbx_suffix, py_suffix, mtl_suffix = (
        _tag_suffixes(tag)
    )

    in_obj = os.path.join(work_dir, u"{0}{1}".format(stem, in_suffix))
    obj_out = os.path.join(work_dir, u"{0}{1}".format(stem, out_suffix))
    out_fbx = os.path.join(work_dir, u"{0}{1}".format(stem, fbx_suffix))
    tmp_py = os.path.join(work_dir, u"{0}{1}".format(stem, py_suffix))

    if not _maya_to_obj(source_node, in_obj):
        raise RuntimeError("Houdini: failed to export source mesh to OBJ")

    script = make_hython_script(
        hipnc_path(), in_obj, obj_out, pct, settings=settings
    )
    with codecs.open(tmp_py, "w", encoding="utf-8") as f:
        f.write(script)

    return {
        "cmd": [as_native_str(hython), as_native_str(tmp_py)],
        "env": houdini_env(),
        "ok_token": "HOUDINI_OK",
        "obj_out": obj_out,
        "out_fbx": out_fbx,
        "cleanup": [
            in_obj,
            obj_out,
            tmp_py,
            os.path.join(work_dir, u"{0}{1}".format(stem, mtl_suffix)),
        ],
    }


def finalize_job(job):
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


def generate_simplified(source_node, work_dir, options=None, tag="houdini",
                        settings=None):
    job = prepare_job(
        source_node, work_dir, options, tag=tag, settings=settings
    )
    try:
        kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "env": job.get("env"),
        }
        if os.name == "nt":
            kwargs["creationflags"] = _NO_WINDOW
        proc = subprocess.Popen(job["cmd"], **kwargs)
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


def cleanup(work_dir, tag="houdini"):
    if not os.path.isdir(work_dir):
        return
    suffixes = _tag_suffixes(tag)
    for fname in os.listdir(work_dir):
        if any(fname.endswith(sfx) for sfx in suffixes):
            try:
                os.remove(os.path.join(work_dir, fname))
            except Exception:
                pass
