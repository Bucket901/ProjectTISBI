# Blender 3.x / 4.x: Scripting -> Open -> Run Script, then select office.glb.
import bpy, math, os
from mathutils import Vector
from bpy_extras.io_utils import ImportHelper
from bpy.props import StringProperty

class TISBI_OT_open_v6(bpy.types.Operator, ImportHelper):
    bl_idname = 'import_scene.tisbi_office_v6'
    bl_label = 'Open Academic KUB V6'
    filename_ext = '.glb'
    filter_glob: StringProperty(default='*.glb', options={'HIDDEN'})

    def execute(self, context):
        path = os.path.abspath(bpy.path.abspath(self.filepath))
        if not os.path.isfile(path):
            self.report({'ERROR'}, 'Select an existing office.glb')
            return {'CANCELLED'}
        # Do not erase an existing project. Work in an independent scene.
        scene = bpy.data.scenes.new('Academic_KUB_TISBI_V6')
        context.window.scene = scene
        bpy.ops.import_scene.gltf(filepath=path)
        imported = list(scene.objects)
        if not imported:
            self.report({'ERROR'}, 'GLB import returned no objects')
            return {'CANCELLED'}
        # Preserve object hierarchy, including the agent roots and waypoint empties.
        for ob in imported:
            if ob.name.startswith('WP_') and ob.type == 'EMPTY':
                ob.empty_display_type = 'PLAIN_AXES'
                ob.empty_display_size = .12
        # glTF uses Y-up; Blender's importer converts it to Z-up automatically.
        target = Vector((0, 0, 1.05))
        camera_data = bpy.data.cameras.new('Office_Camera')
        camera = bpy.data.objects.new('Office_Camera', camera_data)
        scene.collection.objects.link(camera)
        camera.location = (16, -23, 22)
        camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.type = 'ORTHO'
        camera.data.ortho_scale = 26.67
        camera.data.clip_end = 200
        scene.camera = camera
        def light(name, pos, power, size, rgb):
            data = bpy.data.lights.new(name, 'AREA')
            data.energy = power
            data.shape = 'DISK'
            data.size = size
            data.color = rgb
            ob = bpy.data.objects.new(name,data)
            scene.collection.objects.link(ob)
            ob.location = pos
            ob.rotation_euler = (target-ob.location).to_track_quat('-Z','Y').to_euler()
        light('Key',(-10,-12,20),3300,12,(1,.91,.80))
        light('Fill',(11,-5,13),1500,10,(.82,.91,1))
        light('Rim',(1,12,12),1700,9,(1,.95,.84))
        world=bpy.data.worlds.new('Warm Studio')
        scene.world=world; world.use_nodes=True
        bg=world.node_tree.nodes.get('Background')
        bg.inputs['Color'].default_value=(.63,.55,.43,1)
        bg.inputs['Strength'].default_value=.55
        engines={e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items}
        scene.render.engine=next(e for e in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','CYCLES') if e in engines)
        scene.render.resolution_x=1440; scene.render.resolution_y=1080
        scene.render.resolution_percentage=100; scene.render.fps=24
        scene.render.image_settings.file_format='PNG'
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    space=area.spaces.active
                    space.region_3d.view_perspective='CAMERA'
                    space.overlay.show_overlays=False
                    space.shading.type='MATERIAL'
        bpy.ops.file.pack_all()
        folder=os.path.dirname(path)
        base=os.path.join(folder,'academic_kub_TISBI_v6')
        out=base+'.blend'; i=2
        while os.path.exists(out):
            out=base+'_'+str(i)+'.blend'; i+=1
        scene.render.filepath=os.path.join(folder,'blender_render.png')
        bpy.ops.wm.save_as_mainfile(filepath=out)
        print('V6 saved:',out)
        self.report({'INFO'}, 'Saved: '+out)
        return {'FINISHED'}

if __name__=='__main__':
    try:
        bpy.utils.unregister_class(TISBI_OT_open_v6)
    except (RuntimeError, ValueError):
        pass
    bpy.utils.register_class(TISBI_OT_open_v6)
    bpy.ops.import_scene.tisbi_office_v6('INVOKE_DEFAULT')
