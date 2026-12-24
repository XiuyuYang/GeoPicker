# -*- coding: utf-8 -*-
"""
Shared mayapy helpers for GeoPicker Maya reduction plugins.

Plugins in this folder import this module directly inside mayapy workers.
Keep it Python 2.7 / Python 3 compatible (Maya 2020 and Maya 2024).
"""
from __future__ import print_function

import os

import maya.cmds as cmds

from geopicker import (
    as_text_path,
    ensure_dir,
    flatten_preview_export_root,
    freeze_root_at_source_world,
    restore_maya_selection,
    safe_node_filename,
)


def prepare_fbx_export():
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        cmds.loadPlugin("fbxmaya")
    try:
        import maya.mel as mel
        mel.eval("FBXExportShowUI -v false;")
    except Exception:
        pass


def mesh_shapes(root):
    """Return non-intermediate mesh shapes under *root*."""
    shapes = cmds.listRelatives(root, shapes=True, type="mesh", fullPath=True) or []
    if not shapes:
        shapes = cmds.listRelatives(
            root, allDescendents=True, type="mesh", fullPath=True
        ) or []
    out = []
    for shape in shapes:
        try:
            if cmds.getAttr(shape + ".intermediateObject"):
                continue
        except Exception:
            pass
        out.append(shape)
    return out


def face_count(root):
    total = 0
    for shape in mesh_shapes(root):
        try:
            value = cmds.polyEvaluate(shape, face=True)
            if isinstance(value, (list, tuple)):
                total += int(sum(value))
            else:
                total += int(value or 0)
        except Exception:
            pass
    return total


def surface_area(root):
    total = 0.0
    for shape in mesh_shapes(root):
        try:
            value = cmds.polyEvaluate(shape, area=True)
            if isinstance(value, (list, tuple)):
                total += float(sum(value))
            else:
                total += float(value or 0.0)
        except Exception:
            pass
    return total


def bbox_diagonal(root):
    try:
        b = cmds.exactWorldBoundingBox(root)
        dx = float(b[3]) - float(b[0])
        dy = float(b[4]) - float(b[1])
        dz = float(b[5]) - float(b[2])
        return (dx * dx + dy * dy + dz * dz) ** 0.5
    except Exception:
        return 0.0


def duplicate_and_freeze(source_node):
    dupes = cmds.duplicate(
        source_node, returnRootsOnly=True, renameChildren=True
    )
    if not dupes:
        raise RuntimeError(
            "cmds.duplicate returned nothing for: {0}".format(source_node)
        )
    temp = dupes[0]
    temp = freeze_root_at_source_world(temp, source_node)
    if not mesh_shapes(temp):
        raise RuntimeError("Duplicate has no mesh shapes: {0}".format(temp))
    return temp


def run_reduce(source_node, work_dir, options, suffix, reducer):
    """Duplicate, reduce, flatten and export *source_node* to FBX."""
    if options is None:
        options = {}
    try:
        pct = float(options.get("percentage", 50.0))
    except Exception:
        pct = 50.0
    pct = max(0.0, min(100.0, pct))

    stem = options.get("_output_stem") or safe_node_filename(source_node)
    prepare_fbx_export()
    work_dir = ensure_dir(as_text_path(work_dir))
    fbx_path = os.path.join(work_dir, u"{0}{1}".format(stem, suffix))

    saved_sel = cmds.ls(selection=True, long=True) or []
    temp_node = None
    try:
        temp_node = duplicate_and_freeze(source_node)
        cmds.select(temp_node, replace=True)
        reducer(temp_node, pct)
        temp_node = flatten_preview_export_root(temp_node)
        cmds.select(temp_node, replace=True)
        cmds.file(
            fbx_path,
            force=True,
            type="FBX export",
            exportSelected=True,
            preserveReferences=False,
        )
        if not os.path.isfile(fbx_path):
            raise RuntimeError(
                "FBX file was not created at: {0}".format(fbx_path)
            )
        return fbx_path
    finally:
        if temp_node and cmds.objExists(temp_node):
            try:
                cmds.delete(temp_node)
            except Exception:
                pass
        restore_maya_selection(saved_sel)


def reduce_polyreduce(temp_node, pct):
    cmds.polyReduce(
        temp_node,
        percentage=100.0 - pct,
        version=1,
        keepQuadsWeight=1.0,
        triangulate=False,
    )


def reduce_polyreduce_hard(temp_node, pct):
    cmds.polyReduce(
        temp_node,
        percentage=100.0 - pct,
        version=1,
        keepQuadsWeight=1.0,
        triangulate=False,
        keepBorder=True,
        keepBorderWeight=1.0,
        keepHardEdge=True,
        keepHardEdgeWeight=1.0,
        keepCreaseEdge=True,
        keepCreaseEdgeWeight=1.0,
        keepMapBorder=True,
        keepMapBorderWeight=0.5,
        compactness=0.5,
    )


def reduce_remesh(temp_node, pct):
    if pct >= 99.5:
        return
    faces = face_count(temp_node)
    if faces <= 0:
        return
    target_faces = max(4.0, faces * max(0.01, min(1.0, pct / 100.0)))
    area = surface_area(temp_node)
    if area > 0.0:
        # polyRemesh's maxEdgeLength drives density far more reliably than
        # maxTriangleCount; invert its roughly area/edge^2 face count to hit
        # the keep-% budget relative to the source mesh resolution.
        max_edge = (18.0 * area / target_faces) ** 0.5
    else:
        diag = bbox_diagonal(temp_node)
        if diag <= 0.0:
            return
        max_edge = diag * ((18.0 / target_faces) ** 0.5)
    cmds.polyRemesh(
        temp_node,
        maxEdgeLength=max_edge,
        constructionHistory=False,
    )


def cleanup_suffix(work_dir, suffixes):
    if not os.path.isdir(work_dir):
        return
    for fname in os.listdir(work_dir):
        if any(fname.endswith(sfx) for sfx in suffixes):
            try:
                os.remove(os.path.join(work_dir, fname))
            except Exception:
                pass
