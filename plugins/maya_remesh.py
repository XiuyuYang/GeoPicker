# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Maya Remesh
=============================
Runs Maya polyRemesh on a frozen duplicate. Adaptive planar remeshing is
useful for hard-surface blockouts; the keep-% slider maps to an approximate
target edge length rather than an exact triangle count.
"""
from __future__ import print_function

import os
import sys

from geopicker import as_text_path

_PLUGIN_DIR = os.path.dirname(os.path.abspath(as_text_path(__file__)))
if _PLUGIN_DIR not in sys.path:
    sys.path.insert(0, _PLUGIN_DIR)

import _maya_reduce_common as _common

PLUGIN_META = {
    "id":      "maya_remesh",
    "name":    "Maya Remesh",
    "version": "1.0",
    "author":  "GeoPicker",
    "runner":  "mayapy",
    "order":   30,
    "description": (
        "Maya polyRemesh adaptive planar remeshing. Slider maps to an "
        "approximate target edge length; planar areas collapse aggressively."
    ),
}

_SUFFIX = "_remesh.fbx"


def is_available():
    return True


def generate_simplified(source_node, work_dir, options=None):
    return _common.run_reduce(
        source_node,
        work_dir,
        options,
        _SUFFIX,
        _common.reduce_remesh,
    )


def cleanup(work_dir):
    _common.cleanup_suffix(work_dir, (_SUFFIX,))
