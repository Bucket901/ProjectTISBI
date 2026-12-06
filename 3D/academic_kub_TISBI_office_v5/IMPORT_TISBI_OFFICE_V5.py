# АКАДЕМИЧЕСКИЙ КУБ — TISBI OFFICE V5
# Импортируйте сцену, получите аккуратный изометрический вид и сохраните .blend + финальный GLB.
# Blender 3.x / 4.x: Scripting > Open > этот файл > Run Script > выбрать GLB.

import bpy, os, math
from mathutils import Vector
from bpy.props import StringProperty
from bpy.types import Operator

ROOMS = [
    ("METHOD ROOM", -7.05),
    ("SCHEDULE ROOM", -2.35),
    ("CURATOR ROOM", 2.35),
    ("MEETING ROOM", 7.05),
]

def make_material(name, color, roughness=0.65, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def add_room_sign(label, x):
    # Small dark sign plate mounted over each glass entrance.
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 1.28, 3.18))
    plate = bpy.context.object
    plate.name = "RoomSignPlate_" + label.replace(" ", "_")
    plate.dimensions = (1.75, 0.055, 0.34)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    plate.data.materials.append(make_material("RoomSign_Navy", (0.055, 0.095, 0.13), 0.55))

    curve = bpy.data.curves.new("RoomSignText_" + label.replace(" ", "_"), type='FONT')
    curve.body = label
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.size = 0.145
    curve.extrude = 0.001
    obj = bpy.data.objects.new("RoomSignText_" + label.replace(" ", "_"), curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (x, 1.245, 3.18)
    obj.rotation_euler = (math.radians(90), 0, 0)
    obj.data.materials.append(make_material("RoomSign_Lettering", (0.94, 0.93, 0.87), 0.5))
    # Convert to mesh so the lettering survives GLB export.
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

class IMPORT_OT_tisbi_v5(Operator):
    bl_idname = "import_scene.tisbi_office_v5"
    bl_label = "Import TISBI Office V5"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(name="GLB сцена", subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def execute(self, context):
        glb_path = bpy.path.abspath(self.filepath)
        if not glb_path or not os.path.isfile(glb_path):
            self.report({'ERROR'}, "Выберите существующий academic_kub_TISBI_office_v5.glb")
            return {'CANCELLED'}

        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        scene = bpy.context.scene

        # Readable room labels, added as real mesh geometry.
        for label, x in ROOMS:
            add_room_sign(label, x)

        # Camera: elevated isometric view from the open front.
        target = Vector((0.0, -0.1, 1.15))
        bpy.ops.object.camera_add(location=(22.5, -27.5, 22.0))
        camera = bpy.context.object
        camera.name = "TISBI_V5_Isometric_Camera"
        camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
        camera.data.type = 'ORTHO'
        camera.data.ortho_scale = 24.0
        camera.data.lens = 50
        camera.data.clip_end = 150
        scene.camera = camera

        # Soft studio lights.
        bpy.ops.object.light_add(type='AREA', location=(-8.0, -10.0, 18.0))
        key = bpy.context.object
        key.name = "TISBI_V5_Key_Light"
        key.data.energy = 2800
        key.data.shape = 'DISK'
        key.data.size = 13.0
        key.rotation_euler = (math.radians(25), 0, math.radians(-12))

        bpy.ops.object.light_add(type='AREA', location=(10.0, 4.0, 13.0))
        fill = bpy.context.object
        fill.name = "TISBI_V5_Fill_Light"
        fill.data.energy = 1500
        fill.data.size = 10.0

        bpy.ops.object.light_add(type='AREA', location=(-2.0, 5.0, 9.0))
        rim = bpy.context.object
        rim.name = "TISBI_V5_Back_Light"
        rim.data.energy = 950
        rim.data.size = 8.0

        # Scene and render settings.
        world = scene.world or bpy.data.worlds.new("TISBI_V5_World")
        scene.world = world
        world.color = (0.52, 0.48, 0.39)

        engines = {e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items}
        scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'
        scene.render.resolution_x = 1600
        scene.render.resolution_y = 1200
        scene.render.resolution_percentage = 100
        scene.render.fps = 24
        scene.render.image_settings.file_format = 'PNG'
        try:
            scene.view_settings.view_transform = 'AgX'
        except Exception:
            pass

        # Organize by purpose in the Outliner.
        groups = {
            "01_Architecture": [],
            "02_Furniture": [],
            "03_Agents": [],
            "04_Waypoints": [],
            "05_Branding_and_Signs": [],
            "06_Camera_and_Lighting": [],
        }
        for obj in list(scene.objects):
            name = obj.name
            low = name.lower()
            if obj.type in {'CAMERA', 'LIGHT'}:
                groups["06_Camera_and_Lighting"].append(obj)
            elif name.startswith("Agent_"):
                groups["03_Agents"].append(obj)
            elif name.startswith("WP_"):
                groups["04_Waypoints"].append(obj)
            elif "logo" in low or "sign" in low or "tisbi" in low:
                groups["05_Branding_and_Signs"].append(obj)
            elif any(k in low for k in (
                "desk","chair","table","sofa","shelf","book","locker","plant",
                "stair","collab","counter","monitor","keyboard","lounge",
                "coffee","stool","printer","cabinet","armchair","lamp","wheel"
            )):
                groups["02_Furniture"].append(obj)
            else:
                groups["01_Architecture"].append(obj)

        for group_name, objects in groups.items():
            coll = bpy.data.collections.new(group_name)
            scene.collection.children.link(coll)
            for obj in objects:
                for old in list(obj.users_collection):
                    old.objects.unlink(obj)
                coll.objects.link(obj)

        # Open the saved file in camera view rather than an arbitrary underside orbit.
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == 'VIEW_3D':
                    space = area.spaces.active
                    space.region_3d.view_perspective = 'CAMERA'
                    space.overlay.show_floor = False
                    space.overlay.show_axis_x = False
                    space.overlay.show_axis_y = False
                    space.shading.type = 'MATERIAL'

        folder = os.path.dirname(glb_path)
        blend_path = os.path.join(folder, "academic_kub_TISBI_office_v5.blend")
        final_glb = os.path.join(folder, "academic_kub_TISBI_office_v5_FINAL.glb")

        bpy.ops.wm.save_as_mainfile(filepath=blend_path)

        # Export mesh objects only (camera and lights stay in the .blend).
        bpy.ops.object.select_all(action='DESELECT')
        for obj in scene.objects:
            if obj.type == 'MESH':
                obj.select_set(True)
        if bpy.context.selected_objects:
            bpy.ops.export_scene.gltf(
                filepath=final_glb,
                export_format='GLB',
                use_selection=True,
                export_animations=False
            )

        print("TISBI V5 Blender project:", blend_path)
        print("TISBI V5 final web model:", final_glb)
        self.report({'INFO'}, "V5 импортирована. Открывается в изометрическом ракурсе; .blend и FINAL.glb сохранены.")
        return {'FINISHED'}

    def invoke(self, context, event):
        self.filepath = ""
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

def register():
    bpy.utils.register_class(IMPORT_OT_tisbi_v5)
    bpy.ops.import_scene.tisbi_office_v5('INVOKE_DEFAULT')

def unregister():
    bpy.utils.unregister_class(IMPORT_OT_tisbi_v5)

if __name__ == "__main__":
    register()
