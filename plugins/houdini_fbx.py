# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Houdini PolyReduce
====================================
Pipeline: Maya mesh -> OBJ -> Houdini PolyReduce 2.0 -> OBJ -> FBX.
"""
from __future__ import print_function

import os
import sys

from geopicker import as_text_path

_PLUGIN_DIR = os.path.dirname(os.path.abspath(as_text_path(__file__)))
if _PLUGIN_DIR not in sys.path:
    sys.path.insert(0, _PLUGIN_DIR)

import _houdini_common as _common

PLUGIN_META = {
    "id":      "houdini_fbx",
    "name":    "Houdini PolyReduce",
    "version": "1.5",
    "author":  "GeoPicker",
    "runner":  "external",
    "order":   40,
    "description": (
        "Houdini PolyReduce 2.0 (hython) balanced percentage decimation."
    ),
}

HOUDINI_BIN = _common.HOUDINI_BIN
HYTHON = _common.HYTHON
DEFAULT_PCT = _common.DEFAULT_PCT


def is_available():
    return _common.is_available()


def prepare_job(source_node, work_dir, options=None):
    return _common.prepare_job(
        source_node, work_dir, options, tag="houdini", settings=None
    )


def finalize_job(job):
    return _common.finalize_job(job)


def generate_simplified(source_node, work_dir, options=None):
    return _common.generate_simplified(
        source_node, work_dir, options, tag="houdini", settings=None
    )


def cleanup(work_dir):
    _common.cleanup(work_dir, tag="houdini")
