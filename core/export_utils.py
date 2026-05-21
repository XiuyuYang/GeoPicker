# -*- coding: utf-8 -*-
"""Shared mesh export helpers for plugin FBX output."""

# Single preview DAG root used in exported FBX and in-scene reference.
PREVIEW_ROOT_NAME = "_GeoPicker_Preview"


def freeze_source_for_external_tool(source_node):
    """
    Duplicate source_node, bake world transform into vertices (freeze),
    return temp root for export to Houdini / other tools.
    Caller must delete the returned node when done.
    """
    import maya.cmds as cmds

    if not source_node or not cmds.objExists(source_node):
        return None
    dupes = cmds.duplicate(source_node, returnRootsOnly=True)
    if not dupes:
        return None
    return freeze_root_at_source_world(dupes[0], source_node)


def freeze_root_at_source_world(root, source_node):
    """
    Bake source_node world pose into mesh vertices; leave root at origin.
    Preview/replace should NOT apply xform again after this.
    """
    import maya.cmds as cmds

    if not root or not cmds.objExists(root):
        return root
    if not source_node or not cmds.objExists(source_node):
        return root

    try:
        if cmds.listRelatives(root, parent=True, fullPath=True):
            root = cmds.parent(root, world=True)[0]
        t = cmds.xform(source_node, query=True, worldSpace=True, translation=True)
        r = cmds.xform(source_node, query=True, worldSpace=True, rotation=True)
        s = cmds.xform(source_node, query=True, worldSpace=True, scale=True)
        cmds.xform(root, worldSpace=True, translation=t)
        cmds.xform(root, worldSpace=True, rotation=r)
        cmds.xform(root, worldSpace=True, scale=s)
        cmds.makeIdentity(
            root,
            apply=True,
            translate=True,
            rotate=True,
            scale=True,
            jointOrient=True,
        )
    except Exception:
        pass
    return root


def flatten_preview_export_root(root, name=None):
    """
    Collapse duplicate hierarchy so FBX has one transform root (PREVIEW_ROOT_NAME)
    with mesh shapes parented directly underneath — no extra pCube1/group levels.
    """
    import maya.cmds as cmds

    if name is None:
        name = PREVIEW_ROOT_NAME
    if not root or not cmds.objExists(root):
        return root
    root = cmds.ls(root, long=True)[0]
    try:
        if cmds.listRelatives(root, parent=True, fullPath=True):
            root = cmds.parent(root, world=True)[0]
    except Exception:
        pass
    try:
        root = cmds.rename(root, name)
    except Exception:
        pass

    mesh_shapes = (
        cmds.listRelatives(
            root, allDescendents=True, type="mesh", fullPath=True
        )
        or []
    )
    if not mesh_shapes:
        return root

    for shape in mesh_shapes:
        if not cmds.objExists(shape):
            continue
        try:
            cmds.parent(shape, root, relative=True, shape=True)
        except Exception:
            pass

    for child in (
        cmds.listRelatives(root, children=True, type="transform", fullPath=True)
        or []
    ):
        if not cmds.objExists(child):
            continue
        if cmds.listRelatives(child, shapes=True, type="mesh", fullPath=True):
            continue
        try:
            cmds.delete(child)
        except Exception:
            pass
    return root
