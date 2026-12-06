ИСПРАВЛЕННЫЙ ПАКЕТ BLENDER — TISBI OFFICE V2

Проблема предыдущей версии:
Скрипт искал GLB рядом с собой и завершался FileNotFoundError, если файлы лежали в разных папках.

Теперь:
1. Откройте Blender.
2. Перейдите во вкладку Scripting.
3. Нажмите Open и выберите IMPORT_TISBI_OFFICE_SELECT_GLB.py.
4. Нажмите Run Script.
5. Откроется окно выбора файла. Укажите academic_kub_office_TISBI_v2.glb из этого архива.
6. Скрипт импортирует сцену, создаст камеру и свет, а затем сохранит
   academic_kub_office_TISBI_v2.blend в ту же папку, где лежит GLB.

Важно:
- Не выбирайте старый academic_kub_office_v1.blend.
- Выбирать нужно именно файл academic_kub_office_TISBI_v2.glb.
- Сцена содержит статичные модели персонажей; риггинг и анимации будут отдельным этапом.
