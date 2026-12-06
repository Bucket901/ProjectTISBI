# Academic KUB — TISBI V7
# Imports office.glb, prepares collections, creates selectable agent roots,
# builds simple armatures and generates Idle/Walk/Talk/Think actions.
# Also saves .blend and exports an animated GLB.
# Blender 3.x / 4.x.

import bpy, os, math
from mathutils import Vector
from bpy.props import StringProperty
from bpy.types import Operator

ROLE_LABELS = {
    "Coordinator": "Координатор",
    "Methodist": "Методист",
    "Planner": "Планировщик",
    "Curator": "Куратор",
    "Reviewer": "Ревьюер",
}

def ensure_material(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.62
    return mat

def imported_agent_roles(scene):
    roles = set()
    for obj in scene.objects:
        if obj.name.startswith("Agent_"):
            parts = obj.name.split("_")
            if len(parts) > 2:
                roles.add(parts[1])
    return sorted(roles)

def role_origin(scene, role):
    # Prefer torso; fallback to the median location of all objects for this role.
    torso = scene.objects.get(f"Agent_{role}_Torso")
    if torso:
        return torso.location.copy()
    pts = []
    prefix = f"Agent_{role}_"
    for obj in scene.objects:
        if obj.name.startswith(prefix):
            pts.append(obj.location.copy())
    if pts:
        c = Vector((0,0,0))
        for p in pts:
            c += p
        return c / len(pts)
    return Vector((0,0,0))

def ensure_collection(scene, name):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        scene.collection.children.link(coll)
    return coll

def link_exclusive(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)

def create_agent_root(scene, role, loc):
    root = bpy.data.objects.get("AgentRoot_" + role)
    if root is None:
        root = bpy.data.objects.new("AgentRoot_" + role, None)
        root.empty_display_type = 'SPHERE'
        root.empty_display_size = 0.28
        scene.collection.objects.link(root)
    root.location = loc
    root["role"] = role
    root["label_ru"] = ROLE_LABELS.get(role, role)
    return root

def build_armature(scene, role, origin):
    arm_data = bpy.data.armatures.new("ArmatureData_" + role)
    arm = bpy.data.objects.new("Armature_" + role, arm_data)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones
    # root / torso / head
    bones = {}
    def add_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
        bones[name] = b
        return b

    x, y, z = origin.x, origin.y, origin.z
    # Current scene uses Z as vertical in Blender after import
    add_bone("root", (x,y,z-0.95), (x,y,z-0.55))
    add_bone("pelvis", (x,y,z-0.30), (x,y,z+0.05), "root")
    add_bone("spine", (x,y,z-0.05), (x,y,z+0.70), "pelvis")
    add_bone("neck", (x,y,z+0.70), (x,y,z+0.95), "spine")
    add_bone("head", (x,y,z+0.92), (x,y,z+1.52), "neck")

    for side, sign in (("L",-1),("R",1)):
        sx = x + sign*0.34
        add_bone("upper_arm."+side, (sx,y,z+0.55), (x + sign*0.52,y,z+0.20), "spine")
        add_bone("forearm."+side, (x + sign*0.52,y,z+0.20), (x + sign*0.58,y,z-0.08), "upper_arm."+side)
        add_bone("hand."+side, (x + sign*0.58,y,z-0.08), (x + sign*0.62,y,z-0.18), "forearm."+side)

        add_bone("thigh."+side, (x + sign*0.15,y,z-0.35), (x + sign*0.16,y,z-0.82), "pelvis")
        add_bone("shin."+side, (x + sign*0.16,y,z-0.82), (x + sign*0.16,y,z-1.18), "thigh."+side)
        add_bone("foot."+side, (x + sign*0.16,y,z-1.18), (x + sign*0.16,y-0.18,z-1.23), "shin."+side)

    bpy.ops.object.mode_set(mode='OBJECT')
    arm.show_in_front = True
    arm.display_type = 'WIRE'
    arm.data.display_type = 'OCTAHEDRAL'
    return arm

def pick_side_from_name(name):
    low = name.lower()
    if any(tag in low for tag in ("_-1",".l","_l")):
        return "L"
    if any(tag in low for tag in ("_1",".r","_r")):
        return "R"
    return None

def bone_for_object(name):
    low = name.lower()
    side = pick_side_from_name(name)
    if "torso" in low or "tieknot" in low or "tie" in low or "button" in low or "lanyard" in low:
        return "spine"
    if "belt" in low or "buckle" in low or "hips" in low:
        return "pelvis"
    if "neck" in low:
        return "neck"
    if any(k in low for k in ("head","hair","ear","eye","brow","nose","mouth","tongue","idcard")):
        return "head"
    if any(k in low for k in ("shirtsleeve","upperarm")) and side:
        return "upper_arm." + side
    if any(k in low for k in ("forearm","hand","finger")) and side:
        return "forearm." + side
    if "thigh" in low and side:
        return "thigh." + side
    if "shin" in low and side:
        return "shin." + side
    if "shoe" in low and side:
        return "foot." + side
    return "spine"

def rigid_bind_role(scene, role, arm):
    prefix = f"Agent_{role}_"
    count = 0
    for obj in list(scene.objects):
        if obj.type != 'MESH' or not obj.name.startswith(prefix):
            continue
        bone_name = bone_for_object(obj.name)
        if bone_name not in arm.data.bones:
            bone_name = "spine"
        world = obj.matrix_world.copy()
        obj.parent = arm
        obj.parent_type = 'BONE'
        obj.parent_bone = bone_name
        obj.matrix_world = world
        count += 1
    return count

def clear_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0,0,0)
        pb.location = (0,0,0)

def insert_pose(arm, frame, values):
    bpy.context.scene.frame_set(frame)
    clear_pose(arm)
    for bone_name, rot in values.items():
        if bone_name in arm.pose.bones:
            arm.pose.bones[bone_name].rotation_euler = rot
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)

def create_action(arm, name, frames, loop=False):
    if arm.animation_data is None:
        arm.animation_data_create()
    action = bpy.data.actions.new(name)
    arm.animation_data.action = action
    for frame, values in frames:
        insert_pose(arm, frame, values)
    try:
        for fc in action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
            if loop:
                fc.modifiers.new(type='CYCLES')
    except Exception:
        pass
    arm.animation_data.action = None
    return action

def add_role_actions(arm, role):
    actions = []
    actions.append(create_action(arm, f"Agent_{role}_Idle", [
        (1, {"spine": (0.00, 0.00, 0.0), "head": (0.00, 0.00, 0.0)}),
        (12, {"spine": (0.04, 0.00, 0.0), "head": (-0.05, 0.02, 0.0), "upper_arm.L": (0.04,0,0), "upper_arm.R": (-0.04,0,0)}),
        (24, {"spine": (0.00, 0.00, 0.0), "head": (0.00, 0.00, 0.0)}),
    ], loop=True))
    actions.append(create_action(arm, f"Agent_{role}_Walk", [
        (1, {"thigh.L": (0.55,0,0), "shin.L": (-0.25,0,0), "thigh.R": (-0.45,0,0), "shin.R": (0.18,0,0), "upper_arm.L": (-0.35,0,0), "upper_arm.R": (0.35,0,0)}),
        (7, {"thigh.L": (0.05,0,0), "shin.L": (0.0,0,0), "thigh.R": (-0.05,0,0), "shin.R": (0.0,0,0), "upper_arm.L": (-0.05,0,0), "upper_arm.R": (0.05,0,0)}),
        (13, {"thigh.L": (-0.45,0,0), "shin.L": (0.18,0,0), "thigh.R": (0.55,0,0), "shin.R": (-0.25,0,0), "upper_arm.L": (0.35,0,0), "upper_arm.R": (-0.35,0,0)}),
        (19, {"thigh.L": (0.05,0,0), "shin.L": (0.0,0,0), "thigh.R": (-0.05,0,0), "shin.R": (0.0,0,0), "upper_arm.L": (-0.05,0,0), "upper_arm.R": (0.05,0,0)}),
        (25, {"thigh.L": (0.55,0,0), "shin.L": (-0.25,0,0), "thigh.R": (-0.45,0,0), "shin.R": (0.18,0,0), "upper_arm.L": (-0.35,0,0), "upper_arm.R": (0.35,0,0)}),
    ], loop=True))
    actions.append(create_action(arm, f"Agent_{role}_Talk", [
        (1, {"upper_arm.R": (0.00,0.00,0), "forearm.R": (0.00,0.00,0), "head": (0,0,0)}),
        (8, {"upper_arm.R": (-0.55,0.10,0), "forearm.R": (-0.75,0.0,0), "head": (0.05,0.03,0), "upper_arm.L": (0.10,0,0)}),
        (16, {"upper_arm.R": (-0.20,-0.08,0), "forearm.R": (-0.30,0.12,0), "head": (0.00,-0.02,0), "upper_arm.L": (-0.08,0,0)}),
        (24, {"upper_arm.R": (0.00,0.00,0), "forearm.R": (0.00,0.00,0), "head": (0,0,0)}),
    ], loop=False))
    actions.append(create_action(arm, f"Agent_{role}_Think", [
        (1, {"head": (0.00,0.00,0), "upper_arm.L": (0,0,0), "forearm.L": (0,0,0)}),
        (10, {"head": (0.18,0.12,0), "upper_arm.L": (-0.52,0,0), "forearm.L": (-0.95,0,0), "upper_arm.R": (0.05,0,0)}),
        (18, {"head": (0.14,0.10,0), "upper_arm.L": (-0.45,0,0), "forearm.L": (-0.82,0,0)}),
        (24, {"head": (0.00,0.00,0), "upper_arm.L": (0,0,0), "forearm.L": (0,0,0)}),
    ], loop=False))
    arm["available_animations"] = ", ".join([a.name for a in actions])
    return actions

class IMPORT_OT_kub_v7(Operator):
    bl_idname = "import_scene.academic_kub_v7"
    bl_label = "Import Academic KUB V7"
    bl_options = {'REGISTER','UNDO'}

    filepath: StringProperty(name="GLB", subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not path or not os.path.isfile(path):
            self.report({'ERROR'}, "Выберите существующий office.glb")
            return {'CANCELLED'}

        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)
        bpy.ops.import_scene.gltf(filepath=path)
        scene = bpy.context.scene
        scene.frame_start = 1
        scene.frame_end = 48
        scene.render.fps = 24

        # View / render defaults
        eng = {e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items}
        scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in eng else 'BLENDER_EEVEE'
        scene.render.resolution_x = 1600
        scene.render.resolution_y = 1200
        scene.render.resolution_percentage = 100
        try:
            scene.view_settings.view_transform = 'AgX'
        except Exception:
            pass

        # Collections
        coll_arch = ensure_collection(scene, "01_Architecture")
        coll_furn = ensure_collection(scene, "02_Furniture")
        coll_agents = ensure_collection(scene, "03_Agents")
        coll_wp = ensure_collection(scene, "04_Waypoints")
        coll_stage = ensure_collection(scene, "05_Camera_Lights")
        coll_rig = ensure_collection(scene, "06_Agent_Rigs")

        # Organize imported objects
        for obj in list(scene.objects):
            low = obj.name.lower()
            if obj.type in {'CAMERA', 'LIGHT'}:
                link_exclusive(obj, coll_stage)
            elif obj.name.startswith("WP_"):
                link_exclusive(obj, coll_wp)
            elif obj.name.startswith("Agent_"):
                link_exclusive(obj, coll_agents)
            elif any(k in low for k in ("desk","chair","table","sofa","stair","monitor","keyboard","counter","shelf","plant","coffee","cup","sink","toilet","locker","cabinet","printer","screen","lamp","station")):
                link_exclusive(obj, coll_furn)
            else:
                link_exclusive(obj, coll_arch)

        roles = imported_agent_roles(scene)
        report = []

        # Agent roots + rigs
        for role in roles:
            origin = role_origin(scene, role)
            root = create_agent_root(scene, role, origin)
            link_exclusive(root, coll_rig)
            arm = build_armature(scene, role, origin)
            arm.parent = root
            link_exclusive(arm, coll_rig)
            rigid_count = rigid_bind_role(scene, role, arm)
            actions = add_role_actions(arm, role)
            report.append(f"{role}: {rigid_count} parts, {len(actions)} actions")

        # Camera / lights
        bpy.ops.object.camera_add(location=(23.5, -20.5, 14.5))
        cam = bpy.context.object
        cam.name = "AcademicKUB_V7_Camera"
        target = Vector((0.5, 0.0, 2.5))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = 23.0
        scene.camera = cam
        link_exclusive(cam, coll_stage)

        bpy.ops.object.light_add(type='AREA', location=(-8.0, -8.0, 12.0))
        key = bpy.context.object
        key.data.energy = 2600
        key.data.size = 12.0
        key.name = "KeyLight"
        link_exclusive(key, coll_stage)

        bpy.ops.object.light_add(type='AREA', location=(11.0, 3.0, 10.0))
        fill = bpy.context.object
        fill.data.energy = 1400
        fill.data.size = 9.0
        fill.name = "FillLight"
        link_exclusive(fill, coll_stage)

        bpy.ops.object.light_add(type='AREA', location=(4.0, 8.0, 8.0))
        rim = bpy.context.object
        rim.data.energy = 950
        rim.data.size = 8.0
        rim.name = "RimLight"
        link_exclusive(rim, coll_stage)

        # Save .blend and export animated GLB
        folder = os.path.dirname(path)
        blend_path = os.path.join(folder, "academic_kub_Tisbi_V7_animated.blend")
        glb_path = os.path.join(folder, "academic_kub_Tisbi_V7_animated.glb")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)

        bpy.ops.object.select_all(action='SELECT')
        try:
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format='GLB',
                export_animations=True,
                export_animation_mode='ACTIONS'
            )
            export_note = "Animated GLB exported with ACTIONS."
        except TypeError:
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format='GLB',
                export_animations=True
            )
            export_note = "Animated GLB exported; ACTIONS mode unavailable in this Blender version."

        print("Academic KUB V7 imported.")
        print("Saved:", blend_path)
        print("Exported:", glb_path)
        print("Animation report:", "; ".join(report))
        print(export_note)
        self.report({'INFO'}, "V7 импортирована. Созданы риги, 4 анимации на агента и экспортирован animated GLB.")
        return {'FINISHED'}

    def invoke(self, context, event):
        self.filepath = ""
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

def register():
    bpy.utils.register_class(IMPORT_OT_kub_v7)
    bpy.ops.import_scene.academic_kub_v7('INVOKE_DEFAULT')

def unregister():
    bpy.utils.unregister_class(IMPORT_OT_kub_v7)

if __name__ == "__main__":
    register()
