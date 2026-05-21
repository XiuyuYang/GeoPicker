# -*- coding: utf-8 -*-
"""One-shot: purge all GeoPicker preview refs/namespaces from current Maya scene."""
from __future__ import print_function
import sys
sys.path.insert(0, r"d:\Work\GeoPicker")
import maya.cmds as cmds
from core.preview_manager import PreviewManager

pm = PreviewManager()
pm._remove_stale_preview_nodes()
pm._cleanup_preview_namespaces()

refs = [r for r in (cmds.ls(type="reference") or [])
        if pm._is_geopicker_preview_reference(r.split("|")[-1])]
ns = [n for n in (cmds.namespaceInfo(listNamespace=True, recurse=True) or [])
      if "GeoPickerPreview" in n or n.startswith("_GeoPicker")]
print("refs_left", refs)
print("ns_left", ns)
