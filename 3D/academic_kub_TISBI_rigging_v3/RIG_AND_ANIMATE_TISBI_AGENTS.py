# Академический КУБ — Rigging + Idle/Walk/Talk/Think для 5 агентов
# Совместимо с Blender 3.x/4.x.
# Запуск через Scripting > Open > Run Script; выберите GLB в диалоге.

import bpy
import os
import math
from mathutils import Vector
from bpy.props import StringProperty
from bpy.types import Operator

AGENTS = {
    "Coordinator": (-6.4, -3.0),
    "Methodist": (-4.7, 1.25),
    "Planner": (-0.1, 1.15),
    "Curator": (4.0, -0.05),
    "Reviewer": (6.3, 1.0),
}

def add_bone(ebones, name, head, tail, parent=None):
    b = ebones.new(name)
    b.head = head
    b.tail = tail
    b.use_connect = False
    if parent:
        b.parent = ebones[parent]
    return b

def build_armature(agent, x, y):
    arm_data = bpy.data.armatures.new("ArmatureData_" + agent)
    arm = bpy.data.objects.new("Armature_Agent_" + agent, arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones
    for bone in list(eb):
        eb.remove(bone)

    add_bone(eb, "root", (x,y,0.10), (x,y,0.48))
    add_bone(eb, "pelvis", (x,y,0.72), (x,y,1.02), "root")
    add_bone(eb, "spine", (x,y,1.00), (x,y,1.88), "pelvis")
    add_bone(eb, "neck", (x,y,1.86), (x,y,2.15), "spine")
    add_bone(eb, "head", (x,y,2.10), (x,y,2.82), "neck")

    for side, sign in (("L",-1),("R",1)):
        shoulder = (x+sign*0.39,y,1.76)
        elbow = (x+sign*0.51,y-0.015,1.34)
        wrist = (x+sign*0.54,y-0.04,1.08)
        hand_end = (x+sign*0.56,y-0.08,0.98)
        add_bone(eb, "upper_arm."+side, shoulder, elbow, "spine")
        add_bone(eb, "forearm."+side, elbow, wrist, "upper_arm."+side)
        add_bone(eb, "hand."+side, wrist, hand_end, "forearm."+side)

        hip = (x+sign*0.17,y,0.85)
        ankle = (x+sign*0.19,y,0.18)
        toe = (x+sign*0.19,y-0.34,0.12)
        add_bone(eb, "thigh."+side, hip, ankle, "pelvis")
        add_bone(eb, "foot."+side, ankle, toe, "thigh."+side)

    bpy.ops.object.mode_set(mode='OBJECT')
    arm.show_in_front = True
    arm.display_type = 'WIRE'
    arm_data.display_type = 'OCTAHEDRAL'
    arm["agent_id"] = agent.lower()
    arm["role"] = agent
    return arm

def bone_for_object(obj_name):
    n = obj_name.lower()
    if "_hips" in n or "_belt" in n or "_buckle" in n:
        return "pelvis"
    if "_torso" in n or "_tie" in n or "_collar" in n:
        return "spine"
    if "_neck" in n:
        return "neck"
    if any(k in n for k in ("_head","_hair","_ear","_eye","_brow","_nose","_mouth")):
        return "head"
    if "_sleeve_" in n:
        return "upper_arm.L" if n.endswith("_-1") else "upper_arm.R"
    if "_forearm_" in n or "_hand_" in n:
        return "forearm.L" if n.endswith("_-1") else "forearm.R"
    if "_leg_" in n:
        return "thigh.L" if n.endswith("_-1") else "thigh.R"
    if "_shoe_" in n:
        return "foot.L" if n.endswith("_-1") else "foot.R"
    return "spine"

def bind_agent_meshes(agent, arm):
    prefix = "Agent_" + agent + "_"
    count = 0
    bpy.context.view_layer.update()
    for obj in list(bpy.context.scene.objects):
        if not obj.name.startswith(prefix) or obj.type != 'MESH':
            continue
        bone_name = bone_for_object(obj.name)
        if bone_name not in arm.data.bones:
            bone_name = "spine"
        world = obj.matrix_world.copy()
        obj.parent = arm
        obj.parent_type = 'BONE'
        obj.parent_bone = bone_name
        bpy.context.view_layer.update()
        obj.matrix_world = world
        obj["rigged_to"] = arm.name
        obj["bone"] = bone_name
        count += 1
    return count

def set_pose(arm, frame, values):
    bpy.context.scene.frame_set(frame)
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0.0, 0.0, 0.0)
    for bone_name, rot in values.items():
        if bone_name in arm.pose.bones:
            arm.pose.bones[bone_name].rotation_euler = rot
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path="rotation_euler", frame=frame, group=pb.name)

def make_action(arm, agent, action_name, frames, loop=False):
    if arm.animation_data is None:
        arm.animation_data_create()
    action = bpy.data.actions.new(name="Agent_" + agent + "_" + action_name)
    arm.animation_data.action = action
    for frame, values in frames:
        set_pose(arm, frame, values)
    # Smooth interpolation and cyclic modifiers for looping idle/walk.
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

def create_agent_actions(arm, agent):
    idle = make_action(arm, agent, "Idle", [
        (1, {"spine":(0,0,0), "head":(0,0,0), "upper_arm.L":(0,0,0), "upper_arm.R":(0,0,0)}),
        (12, {"spine":(0.025,0,0), "head":(0,0.025,0), "upper_arm.L":(0.015,0,0), "upper_arm.R":(-0.015,0,0)}),
        (24, {"spine":(0,0,0), "head":(0,0,0), "upper_arm.L":(0,0,0), "upper_arm.R":(0,0,0)}),
    ], True)
    walk = make_action(arm, agent, "Walk", [
        (1, {"thigh.L":(0.48,0,0), "thigh.R":(-0.48,0,0), "upper_arm.L":(-0.30,0,0), "upper_arm.R":(0.30,0,0), "spine":(0.04,0,0)}),
        (7, {"thigh.L":(0,0,0), "thigh.R":(0,0,0), "upper_arm.L":(0,0,0), "upper_arm.R":(0,0,0), "spine":(0,0,0)}),
        (13, {"thigh.L":(-0.48,0,0), "thigh.R":(0.48,0,0), "upper_arm.L":(0.30,0,0), "upper_arm.R":(-0.30,0,0), "spine":(-0.04,0,0)}),
        (19, {"thigh.L":(0,0,0), "thigh.R":(0,0,0), "upper_arm.L":(0,0,0), "upper_arm.R":(0,0,0), "spine":(0,0,0)}),
        (25, {"thigh.L":(0.48,0,0), "thigh.R":(-0.48,0,0), "upper_arm.L":(-0.30,0,0), "upper_arm.R":(0.30,0,0), "spine":(0.04,0,0)}),
    ], True)
    talk = make_action(arm, agent, "Talk", [
        (1, {"upper_arm.R":(0,0,0), "forearm.R":(0,0,0), "head":(0,0,0)}),
        (8, {"upper_arm.R":(-0.35,0.10,0), "forearm.R":(-0.55,0,0), "head":(0,0.04,0)}),
        (16, {"upper_arm.R":(-0.15,-0.08,0), "forearm.R":(-0.25,0.10,0), "head":(0,0,0)}),
        (24, {"upper_arm.R":(0,0,0), "forearm.R":(0,0,0), "head":(0,0,0)}),
    ])
    think = make_action(arm, agent, "Think", [
        (1, {"head":(0,0,0), "upper_arm.L":(0,0,0), "forearm.L":(0,0,0)}),
        (10, {"head":(0.08,0.10,0), "upper_arm.L":(-0.45,0,0), "forearm.L":(-0.95,0,0)}),
        (18, {"head":(0.06,0.08,0), "upper_arm.L":(-0.42,0,0), "forearm.L":(-0.85,0,0)}),
        (24, {"head":(0,0,0), "upper_arm.L":(0,0,0), "forearm.L":(0,0,0)}),
    ])
    arm["available_animations"] = "Idle, Walk, Talk, Think"
    return [idle, walk, talk, think]

class IMPORT_OT_tisbi_rig(Operator):
    bl_idname = "import_scene.tisbi_rigged_office"
    bl_label = "Import and Rig TISBI Office"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(name="GLB файл", subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def execute(self, context):
        glb = bpy.path.abspath(self.filepath)
        if not glb or not os.path.isfile(glb):
            self.report({'ERROR'}, "Не найден GLB. Выберите academic_kub_office_TISBI_v2.glb")
            return {'CANCELLED'}

        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)
        bpy.ops.import_scene.gltf(filepath=glb)

        report = []
        for agent, (x,y) in AGENTS.items():
            arm = build_armature(agent, x, y)
            mesh_count = bind_agent_meshes(agent, arm)
            actions = create_agent_actions(arm, agent)
            report.append("%s: %d mesh parts, %d actions" % (agent, mesh_count, len(actions)))

        scene = bpy.context.scene
        scene.frame_start = 1
        scene.frame_end = 24
        scene.render.fps = 24

        # Create a camera for a convenient inspection view if none exists.
        if scene.camera is None:
            target = Vector((0,0,1))
            bpy.ops.object.camera_add(location=(22,-27,23))
            cam = bpy.context.object
            cam.name = "TISBI_Office_Camera"
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
            cam.data.type = 'ORTHO'
            cam.data.ortho_scale = 23.5
            scene.camera = cam

        # Save editable Blender scene beside source GLB.
        folder = os.path.dirname(glb)
        blend_path = os.path.join(folder, "academic_kub_office_TISBI_v3_RIGGED.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)

        # Export scene with animation actions, if this Blender version supports it.
        glb_out = os.path.join(folder, "academic_kub_office_TISBI_v3_RIGGED.glb")
        bpy.ops.object.select_all(action='SELECT')
        try:
            bpy.ops.export_scene.gltf(
                filepath=glb_out,
                export_format='GLB',
                export_animations=True,
                export_animation_mode='ACTIONS'
            )
            export_note = "GLB экспортирован с ACTIONS."
        except TypeError:
            bpy.ops.export_scene.gltf(
                filepath=glb_out,
                export_format='GLB',
                export_animations=True
            )
            export_note = "GLB экспортирован; режим ACTIONS недоступен в этой версии Blender."

        self.report({'INFO'}, "Готово. " + "; ".join(report))
        print("RIGGING REPORT:", "; ".join(report))
        print(export_note)
        print("BLEND:", blend_path)
        print("GLB:", glb_out)
        return {'FINISHED'}

    def invoke(self, context, event):
        self.filepath = ""
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

def register():
    bpy.utils.register_class(IMPORT_OT_tisbi_rig)
    bpy.ops.import_scene.tisbi_rigged_office('INVOKE_DEFAULT')

def unregister():
    bpy.utils.unregister_class(IMPORT_OT_tisbi_rig)

if __name__ == "__main__":
    register()
