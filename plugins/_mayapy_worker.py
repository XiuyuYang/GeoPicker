# -*- coding: utf-8 -*-
"""
GeoPicker mayapy worker — run inside mayapy, not Maya GUI.

argv:
  1 tool_root
  2 plugin .py path
  3 source FBX path
  4 work_dir
  5 options JSON path
  6 result JSON path
"""
from __future__ import print_function

import json
import os
import sys
import traceback

try:
    _TEXT = unicode  # noqa: F821
except NameError:
    _TEXT = str


def _import_path(path):
    """imp.load_source() takes bytes on Python 2 and str on Python 3."""
    if sys.version_info[0] >= 3:
        return path if isinstance(path, _TEXT) else _TEXT(path)
    if isinstance(path, bytes):
        return path
    return path.encode(sys.getfilesystemencoding() or "utf-8")


def _load_source_module(module_name, path):
    base, ext = os.path.splitext(path)
    if ext.lower() in (".pyc", ".pyo"):
        source = base + ".py"
        if os.path.isfile(source):
            path = source
    if sys.version_info[0] >= 3:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            module_name, _import_path(path)
        )
        if spec is None or spec.loader is None:
            raise ImportError("cannot load plugin: %s" % repr(path))
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(module_name, None)
            raise
        return module
    import imp
    module = imp.load_source(module_name, _import_path(path))
    try:
        module.__file__ = _import_path(path)
    except Exception:
        pass
    return module


def _write_result(path, payload):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    raw = json.dumps(payload)
    with open(path, "w") as f:
        f.write(raw)


def _pick_root(cmds):
    """Pick a top-level mesh transform from the imported FBX."""
    meshes = cmds.ls(type="mesh", long=True) or []
    roots = []
    for shape in meshes:
        parents = cmds.listRelatives(shape, parent=True, fullPath=True) or []
        for p in parents:
            # climb to world root
            node = p
            while True:
                par = cmds.listRelatives(node, parent=True, fullPath=True) or []
                if not par:
                    break
                node = par[0]
            if node not in roots:
                roots.append(node)
    if roots:
        return roots[0]
    transforms = cmds.ls(assemblies=True, long=True) or []
    if transforms:
        return transforms[0]
    raise RuntimeError("mayapy worker: no mesh transform after FBX import")


def main(argv):
    if len(argv) < 7:
        sys.stderr.write("usage: _mayapy_worker.py tool_root plugin src_fbx work_dir options.json result.json\n")
        return 2

    tool_root = argv[1]
    plugin_path = argv[2]
    src_fbx = argv[3]
    work_dir = argv[4]
    options_path = argv[5]
    result_path = argv[6]

    if tool_root not in sys.path:
        sys.path.insert(0, tool_root)

    options = {}
    try:
        with open(options_path, "r") as f:
            options = json.loads(f.read())
    except Exception:
        options = {}

    try:
        import maya.standalone
        maya.standalone.initialize(name="python")
    except Exception as e:
        _write_result(result_path, {"ok": False, "error": "standalone init: %s" % repr(e)})
        return 1

    exit_code = 0
    try:
        import maya.cmds as cmds

        if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
            cmds.loadPlugin("fbxmaya")
        try:
            import maya.mel as mel
            mel.eval("FBXExportShowUI -v false;")
        except Exception:
            pass

        cmds.file(new=True, force=True)
        cmds.file(
            src_fbx,
            i=True,
            type="FBX",
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
            options="fbx",
        )
        root = _pick_root(cmds)

        module_name = "geopicker_mayapy_plugin_%s" % os.path.splitext(os.path.basename(plugin_path))[0]
        module = _load_source_module(module_name, plugin_path)

        fbx_path = module.generate_simplified(root, work_dir, options)
        if not fbx_path or not os.path.isfile(fbx_path):
            raise RuntimeError("plugin did not produce FBX: %s" % repr(fbx_path))

        try:
            from geopicker import write_viewer_mesh_cache_from_fbx
            write_viewer_mesh_cache_from_fbx(fbx_path)
        except Exception:
            pass

        _write_result(result_path, {"ok": True, "fbx_path": fbx_path})
    except Exception as e:
        exit_code = 1
        _write_result(
            result_path,
            {
                "ok": False,
                "error": "%s\n%s" % (repr(e), traceback.format_exc()),
            },
        )
    finally:
        try:
            import maya.standalone
            maya.standalone.uninitialize()
        except Exception:
            pass

    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
