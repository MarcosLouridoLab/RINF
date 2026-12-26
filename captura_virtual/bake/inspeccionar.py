import bpy
for o in bpy.data.objects:
    print("OBJ", o.name, o.type, tuple(round(v,4) for v in o.location), tuple(round(v,4) for v in o.rotation_euler), tuple(round(v,4) for v in o.scale), o.parent.name if o.parent else None)
    if o.type=="MESH":
        m=o.data; print("  mesh", m.name, len(m.vertices), len(m.polygons), [uv.name for uv in m.uv_layers], [s.material.name if s.material else None for s in o.material_slots])
for mat in bpy.data.materials:
    if mat.use_nodes:
        print("MAT", mat.name, [(n.type, n.name, getattr(n,'image',None) and n.image.name) for n in mat.node_tree.nodes])
        for l in mat.node_tree.links: print("   link", l.from_node.name, l.from_socket.name, "->", l.to_node.name, l.to_socket.name)
for im in bpy.data.images:
    print("IMG", im.name, im.filepath, im.size[:], im.colorspace_settings.name, im.packed_file is not None, im.depth, im.is_float)
for lib in bpy.data.libraries: print("LIB", lib.filepath)
