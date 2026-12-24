# -*- coding: utf-8 -*-
"""
GeoPicker Plugin: Houdini Hard Surface
======================================
Houdini PolyReduce 2.0 preset tuned for hard surfaces: attempts to preserve
quads and weights open boundaries and attribute/UV seams more heavily.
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
    "id":      "houdini_hard_surface",
    "name":    "Houdini Hard Surface",
    "version": "1.0",
    "author":  "GeoPicker",
    "runner":  "external",
    "order":   50,
    "description": (
        "Houdini PolyReduce 2.0 tuned for hard surfaces: preserves quads and "
        "strengthens boundary and UV-seam weights."
    ),
}

DEFAULT_PCT = _common.DEFAULT_PCT
HARD_SURFACE_SETTINGS = {
    "target": 0,
    "preservequads": 1,
    "boundaryweight": 2.5,
    "vattribseamweight": 2.5,
}


def is_available():
    return _common.is_available()


def prepare_job(source_node, work_dir, options=None):
    return _common.prepare_job(
        source_node,
        work_dir,
        options,
        tag="houdini_hs",
        settings=HARD_SURFACE_SETTINGS,
    )


def finalize_job(job):
    return _common.finalize_job(job)


def generate_simplified(source_node, work_dir, options=None):
    return _common.generate_simplified(
        source_node,
        work_dir,
        options,
        tag="houdini_hs",
        settings=HARD_SURFACE_SETTINGS,
    )


def cleanup(work_dir):
    _common.cleanup(work_dir, tag="houdini_hs")
