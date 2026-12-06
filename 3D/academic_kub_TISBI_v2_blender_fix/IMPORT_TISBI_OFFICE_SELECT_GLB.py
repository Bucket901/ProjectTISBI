# Академический КУБ — импорт TISBI Office V2 в Blender
# Запуск: Blender > Scripting > Open > этот файл > Run Script.
# После запуска выберите academic_kub_office_TISBI_v2.glb в окне проводника.

import bpy
import os
import math
from mathutils import Vector
from bpy.props import StringProperty
from bpy.types import Operator

class IMPORT_OT_tisbi_office_glb(Operator):
    bl_idname = "import_scene.tisbi_office_glb"
    bl_label = "Import TISBI Office GLB"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(
        name="GLB файл",
        description="Выберите academic_kub_office_TISBI_v2.glb",
        subtype='FILE_PATH'
    )

    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def execute(self, context):
        glb_path = bpy.path.abspath(self.filepath)

        if not glb_path or not os.path.isfile(glb_path):
            self.report({'ERROR'}, "GLB-файл не найден. Выберите существующий .glb файл.")
            return {'CANCELLED'}

        # Очистить текущую сцену
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)

        # Импортировать геометрию, материалы и встроенные текстуры
        bpy.ops.import_scene.gltf(filepath=glb_path)

        scene = bpy.context.scene

        # Сгруппировать импортированные объекты
        office = bpy.data.collections.get("TISBI_Office_3D")
        if office is None:
            office = bpy.data.collections.new("TISBI_Office_3D")
            scene.collection.children.link(office)

        for obj in list(scene.objects):
            if obj.name.startswith("TISBI_Office_") or obj.name == "TISBI_Logo_Plaque":
                pass
            # Не перемещаем объекты, если они уже в целевой коллекции.
            if office not in obj.users_collection:
                for old_collection in list(obj.users_collection):
                    old_collection.objects.unlink(obj)
                office.objects.link(obj)

        # Камера: изометрический вид всего офиса
        target = Vector((0.0, 0.0, 1.0))
        bpy.ops.object.camera_add(location=(22.0, -27.0, 23.0))
        camera = bpy.context.object
        camera.name = "TISBI_Office_Camera"
        direction = target - camera.location
        camera.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        camera.data.type = 'ORTHO'
        camera.data.ortho_scale = 23.5
        scene.camera = camera

        # Мягкий свет
        bpy.ops.object.light_add(type='AREA', location=(0.0, -7.0, 17.0))
        key = bpy.context.object
        key.name = "TISBI_Key_Light"
        key.data.energy = 2200
        key.data.shape = 'DISK'
        key.data.size = 12.0

        bpy.ops.object.light_add(type='AREA', location=(-10.0, 3.0, 10.0))
        fill = bpy.context.object
        fill.name = "TISBI_Fill_Light"
        fill.data.energy = 1100
        fill.data.size = 9.0

        # Отдельная коллекция для камеры и света
        stage = bpy.data.collections.get("TISBI_Camera_Lighting")
        if stage is None:
            stage = bpy.data.collections.new("TISBI_Camera_Lighting")
            scene.collection.children.link(stage)

        for obj in (camera, key, fill):
            for old_collection in list(obj.users_collection):
                old_collection.objects.unlink(obj)
            stage.objects.link(obj)

        # Совместимость Eevee между версиями Blender
        available_engines = {
            item.identifier
            for item in scene.render.bl_rna.properties['engine'].enum_items
        }
        scene.render.engine = (
            'BLENDER_EEVEE_NEXT'
            if 'BLENDER_EEVEE_NEXT' in available_engines
            else 'BLENDER_EEVEE'
        )
        scene.render.resolution_x = 1600
        scene.render.resolution_y = 1200
        scene.render.resolution_percentage = 100
        scene.render.fps = 24
        scene.render.image_settings.file_format = 'PNG'

        # Сохранить .blend рядом с выбранным GLB
        output_dir = os.path.dirname(glb_path)
        blend_path = os.path.join(output_dir, "academic_kub_office_TISBI_v2.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)

        self.report({'INFO'}, "Готово! Сцена импортирована и сохранена: " + blend_path)
        print("TISBI Office V2 saved:", blend_path)
        return {'FINISHED'}

    def invoke(self, context, event):
        self.filepath = ""
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


def register():
    bpy.utils.register_class(IMPORT_OT_tisbi_office_glb)
    bpy.ops.import_scene.tisbi_office_glb('INVOKE_DEFAULT')


def unregister():
    bpy.utils.unregister_class(IMPORT_OT_tisbi_office_glb)


if __name__ == "__main__":
    register()
