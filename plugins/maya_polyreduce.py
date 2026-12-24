# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Maya PolyReduce
===================================
Runs inside mayapy (runner=mayapy). Receives an already-imported source mesh,
applies polyReduce, exports FBX.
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
    "id":      "maya_polyreduce",
    "name":    "Maya PolyReduce",
    "version": "1.1",
    "author":  "GeoPicker",
    "runner":  "mayapy",
    "order":   10,
    "description": (
        "Maya PolyReduce balanced edge collapse: percentage-based reduction "
        "with quad weighting."
    ),
}

_SUFFIX = "_polyreduce.fbx"


def is_available():
    return True


def generate_simplified(source_node, work_dir, options=None):
    return _common.run_reduce(
        source_node,
        work_dir,
        options,
        _SUFFIX,
        _common.reduce_polyreduce,
    )


def cleanup(work_dir):
    _common.cleanup_suffix(work_dir, (_SUFFIX,))
