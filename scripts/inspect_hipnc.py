# -*- coding: utf-8 -*-
"""
Run with hython to inspect all nodes in a .hipnc file.
Usage: hython inspect_hipnc.py <path_to.hipnc>
"""
import sys
import hou

hip = sys.argv[1] if len(sys.argv) > 1 else None
if not hip:
    print("Usage: hython inspect_hipnc.py <path.hipnc>")
    sys.exit(1)

hou.hipFile.load(hip)

def dump(node, indent=0):
    t = node.type().name()
    n = node.path()
    pnames = [p.name() for p in node.parms()]
    # Only show parms with likely-relevant names
    key_parms = [p for p in node.parms()
                 if any(k in p.name().lower()
                        for k in ('file','path','output','sopout','reduce','percent','target'))]
    pinfo = ", ".join("{0}={1!r}".format(p.name(), p.eval()) for p in key_parms)
    print("  " * indent + "[{0}] {1}  ({2})".format(t, n, pinfo))
    for child in node.children():
        dump(child, indent + 1)

print("\n=== Scene tree ===")
dump(hou.node("/"))
print("\n=== /obj children ===")
for n in hou.node("/obj").children():
    print("  ", n.path(), n.type().name())
    for c in n.children():
        pinfo = []
        for pn in ('file','filemode','sopoutput','soppath','percentage','target'):
            p = c.parm(pn)
            if p is not None:
                pinfo.append("{0}={1!r}".format(pn, p.eval()))
        print("    ", c.path(), c.type().name(), " | ".join(pinfo))

print("\n=== /out children ===")
for n in hou.node("/out").children():
    pinfo = []
    for pn in ('sopoutput','soppath','output'):
        p = n.parm(pn)
        if p is not None:
            pinfo.append("{0}={1!r}".format(pn, p.eval()))
    print("  ", n.path(), n.type().name(), " | ".join(pinfo))
