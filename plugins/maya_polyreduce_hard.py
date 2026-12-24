# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Maya PolyReduce (Hard Surface)
================================================
PolyReduce preset intended for high-to-low hard-surface conversion:
preserves boundaries, hard edges, crease edges, UV borders and quad weight.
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
    "id":      "maya_polyreduce_hard",
    "name":    "Maya Hard Surface",
    "version": "1.0",
    "author":  "GeoPicker",
    "runner":  "mayapy",
    "order":   20,
    "description": (
        "Maya PolyReduce tuned for hard surfaces: keeps borders, hard and "
        "crease edges, UV map borders and quad weighting."
    ),
}

_SUFFIX = "_hard_surface.fbx"


def is_available():
    return True


def generate_simplified(source_node, work_dir, options=None):
    return _common.run_reduce(
        source_node,
        work_dir,
        options,
        _SUFFIX,
        _common.reduce_polyreduce_hard,
    )


def cleanup(work_dir):
    _common.cleanup_suffix(work_dir, (_SUFFIX,))
