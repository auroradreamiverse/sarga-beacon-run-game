"""Create the authored Beacon prop in the opened Blender seed scene."""
import sys

import bpy

target = sys.argv[sys.argv.index("--") + 1]
beacon = bpy.data.objects["Cube"]
beacon.name = "Beacon"
beacon.data.name = "Beacon"
beacon.dimensions = (0.32, 0.32, 0.65)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bevel = beacon.modifiers.new(name="Rounded edges", type="BEVEL")
bevel.width = 0.035
bevel.segments = 4
material = bpy.data.materials.new(name="BeaconCopper")
material.diffuse_color = (0.72, 0.21, 0.07, 1)
material.use_nodes = True
principled = material.node_tree.nodes.get("Principled BSDF")
principled.inputs["Base Color"].default_value = material.diffuse_color
principled.inputs["Metallic"].default_value = 0.55
principled.inputs["Roughness"].default_value = 0.24
beacon.data.materials.clear()
beacon.data.materials.append(material)
bpy.ops.wm.save_as_mainfile(filepath=target)
