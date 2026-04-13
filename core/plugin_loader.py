# -*- coding: utf-8 -*-
"""
GeoPicker - Plugin Loader
==========================
Scans the plugins/ directory, dynamically loads each module,
validates the interface, and returns a list of usable plugin descriptors.

Plugin requirements:
  - PLUGIN_META dict with at least "id" and "name" keys
  - generate_simplified(source_node, work_dir, options=None) function
  - is_available() function (optional; assumed True if missing)
  - generate_simplified must return a valid FBX file path (str)
"""

import os
import sys
import imp
import traceback

import maya.cmds as cmds


def _to_bytes_path(path):
    """
    imp.load_source() in Python 2 requires a byte-string path.
    Encode unicode paths using the filesystem encoding.
    """
    if isinstance(path, bytes):
        return path
    return path.encode(sys.getfilesystemencoding() or "mbcs")

REQUIRED_META_KEYS = ["id", "name"]
REQUIRED_FUNCTIONS = ["generate_simplified"]


def load_plugins(plugin_dir):
    """
    Scan plugin_dir and load all valid plugins.

    Returns a list of dicts:
        {
            "meta":   PLUGIN_META dict from the module,
            "module": the loaded Python module object
        }
    """
    plugins = []

    if not os.path.isdir(plugin_dir):
        cmds.warning("[GeoPicker] Plugin directory not found: {0}".format(plugin_dir))
        return plugins

    py_files = sorted([
        f for f in os.listdir(plugin_dir)
        if f.endswith(".py") and not f.startswith("_")
    ])

    if not py_files:
        cmds.warning("[GeoPicker] No plugin files found in: {0}".format(plugin_dir))
        return plugins

    for filename in py_files:
        module_name = "geopicker_plugin_{0}".format(filename[:-3])
        filepath = os.path.join(plugin_dir, filename)

        # ---- Load module ----
        try:
            module = imp.load_source(module_name, _to_bytes_path(filepath))
        except Exception:
            cmds.warning(
                "[GeoPicker] Failed to import plugin '{0}':\n{1}".format(
                    filename, traceback.format_exc()
                )
            )
            continue

        # ---- Validate PLUGIN_META ----
        if not hasattr(module, "PLUGIN_META"):
            cmds.warning(
                "[GeoPicker] Plugin '{0}' is missing PLUGIN_META — skipped.".format(filename)
            )
            continue

        meta = module.PLUGIN_META
        if not isinstance(meta, dict):
            cmds.warning(
                "[GeoPicker] Plugin '{0}' PLUGIN_META is not a dict — skipped.".format(filename)
            )
            continue

        missing_keys = [k for k in REQUIRED_META_KEYS if k not in meta]
        if missing_keys:
            cmds.warning(
                "[GeoPicker] Plugin '{0}' PLUGIN_META missing keys {1} — skipped.".format(
                    filename, missing_keys
                )
            )
            continue

        # ---- Validate required functions ----
        missing_fns = [
            fn for fn in REQUIRED_FUNCTIONS
            if not hasattr(module, fn) or not callable(getattr(module, fn))
        ]
        if missing_fns:
            cmds.warning(
                "[GeoPicker] Plugin '{0}' missing functions {1} — skipped.".format(
                    filename, missing_fns
                )
            )
            continue

        # ---- Check availability ----
        if hasattr(module, "is_available"):
            try:
                available = module.is_available()
            except Exception:
                cmds.warning(
                    "[GeoPicker] Plugin '{0}' is_available() raised an exception — skipped.".format(
                        filename
                    )
                )
                continue
        else:
            available = True

        if not available:
            print("[GeoPicker] Plugin '{0}' reports not available — skipped.".format(
                meta["name"]
            ))
            continue

        existing_ids = [p["meta"]["id"] for p in plugins]
        if meta["id"] in existing_ids:
            print("[GeoPicker] Plugin '{0}' has duplicate id '{1}' — skipped.".format(
                meta["name"], meta["id"]
            ))
            continue

        plugins.append({"meta": meta, "module": module})
        print("[GeoPicker] Loaded plugin: {0} v{1}".format(
            meta["name"], meta.get("version", "?")
        ))

    print("[GeoPicker] Total plugins loaded: {0}".format(len(plugins)))
    return plugins
