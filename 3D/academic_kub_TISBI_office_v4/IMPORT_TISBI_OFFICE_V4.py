# Академический КУБ — TISBI Office V4: подготовка сцены Blender
# Откройте в Blender > Scripting > Run Script, затем выберите GLB-файл.
import bpy, os, math
from mathutils import Vector
from bpy.props import StringProperty
from bpy.types import Operator

def add_text(label, location, size=0.20):
    curve = bpy.data.curves.new("Text_" + label, type='FONT')
    curve.body = label
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.size = size
    obj = bpy.data.objects.new("Sign_" + label.replace(" ","_"), curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.radians(90), 0, 0)
    mat = bpy.data.materials.new("SignInk_" + label.replace(" ","_"))
    mat.diffuse_color = (0.92, 0.91, 0.84, 1)
    obj.data.materials.append(mat)
    return obj

class IMPORT_OT_tisbi_v4(Operator):
    bl_idname = "import_scene.tisbi_office_v4"
    bl_label = "Import TISBI Office V4"
    bl_options = {'REGISTER','UNDO'}
    filepath: StringProperty(name="GLB", subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def execute(self, context):
        path=bpy.path.abspath(self.filepath)
        if not path or not os.path.isfile(path):
            self.report({'ERROR'},"Выберите существующий GLB-файл.")
            return {'CANCELLED'}
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)
        bpy.ops.import_scene.gltf(filepath=path)
        scene=bpy.context.scene

        # Labels for all five functional zones
        for label,x in [
            ("METHOD ROOM",-7.0),("SCHEDULE ROOM",-2.3),
            ("CURATOR ROOM",2.4),("MEETING ROOM",7.1)
        ]:
            add_text(label,(x,6.22,4.05),.20)
        add_text("TISBI COLLEGE",(-8.6,-2.53,2.72),.24)

        # Orthographic camera matching the reference's isometric cutaway composition
        target=Vector((0.0,0.0,1.35))
        bpy.ops.object.camera_add(location=(23.5,-30.0,25.0))
        camera=bpy.context.object
        camera.name="TISBI_V4_Isometric_Camera"
        camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.type='ORTHO'
        camera.data.ortho_scale=25.0
        scene.camera=camera

        # Soft studio lighting
        bpy.ops.object.light_add(type='AREA', location=(-7.0,-10.0,19.0))
        key=bpy.context.object
        key.name="TISBI_V4_Key_Light"
        key.data.energy=2600
        key.data.shape='DISK'
        key.data.size=13.0
        key.rotation_euler=(math.radians(24),0,math.radians(-12))

        bpy.ops.object.light_add(type='AREA', location=(10.0,4.0,14.0))
        fill=bpy.context.object
        fill.name="TISBI_V4_Fill_Light"
        fill.data.energy=1500
        fill.data.size=10.0

        # Set world background to a warm beige studio tone
        world=scene.world or bpy.data.worlds.new("TISBI_World")
        scene.world=world
        world.color=(0.55,0.49,0.37)

        available={item.identifier for item in scene.render.bl_rna.properties['engine'].enum_items}
        scene.render.engine='BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in available else 'BLENDER_EEVEE'
        scene.render.resolution_x=1600
        scene.render.resolution_y=1200
        scene.render.resolution_percentage=100
        scene.render.image_settings.file_format='PNG'
        scene.render.fps=24

        # organize objects into collections by semantic prefixes
        root=scene.collection
        groups={
            "01_Architecture":[],
            "02_Furniture":[],
            "03_Agents":[],
            "04_Waypoints":[],
            "05_Branding_Signs":[],
            "06_Camera_Lighting":[]
        }
        for obj in list(scene.objects):
            n=obj.name
            if n.startswith("Agent_"): groups["03_Agents"].append(obj)
            elif n.startswith("WP_"): groups["04_Waypoints"].append(obj)
            elif n.startswith(("Sign_","TISBI_Logo")) or n.startswith("Text_"): groups["05_Branding_Signs"].append(obj)
            elif obj.type in {'CAMERA','LIGHT'}: groups["06_Camera_Lighting"].append(obj)
            elif any(k in n.lower() for k in ("desk","chair","table","sofa","shelf","book","locker","plant","stair","collab","counter","monitor","keyboard","lounge","coffee","stool")):
                groups["02_Furniture"].append(obj)
            else: groups["01_Architecture"].append(obj)

        for name, objects in groups.items():
            coll=bpy.data.collections.new(name)
            root.children.link(coll)
            for obj in objects:
                for old in list(obj.users_collection):
                    old.objects.unlink(obj)
                coll.objects.link(obj)

        folder=os.path.dirname(path)
        blend=os.path.join(folder,"academic_kub_TISBI_office_v4.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("TISBI V4 saved:",blend)
        self.report({'INFO'},"Сцена V4 импортирована. Сохранён .blend: "+blend)
        return {'FINISHED'}

    def invoke(self,context,event):
        self.filepath=""
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

def register():
    bpy.utils.register_class(IMPORT_OT_tisbi_v4)
    bpy.ops.import_scene.tisbi_office_v4('INVOKE_DEFAULT')

def unregister():
    bpy.utils.unregister_class(IMPORT_OT_tisbi_v4)

if __name__=="__main__":
    register()
