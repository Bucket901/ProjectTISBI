АКАДЕМИЧЕСКИЙ КУБ — ЭТАП 3D RIGGING / ANIMATION (V3)

Содержимое:
- academic_kub_office_TISBI_v2.glb — исходная сцена TISBI Office V2.
- RIG_AND_ANIMATE_TISBI_AGENTS.py — Blender-скрипт для создания скелетов и 4 анимаций.
- tisbi_logo.webp — логотип TISBI.

КАК ЗАПУСТИТЬ:
1. Распакуйте архив в любую папку.
2. Откройте Blender и перейдите в Scripting.
3. Откройте RIG_AND_ANIMATE_TISBI_AGENTS.py.
4. Нажмите Run Script.
5. В открывшемся окне выберите academic_kub_office_TISBI_v2.glb.
6. Дождитесь выполнения. Скрипт сохранит рядом с GLB:
   academic_kub_office_TISBI_v3_RIGGED.blend
   academic_kub_office_TISBI_v3_RIGGED.glb

ЧТО СОЗДАЁТСЯ:
- 5 Armature: Coordinator, Methodist, Planner, Curator, Reviewer.
- Именованные кости: root, pelvis, spine, neck, head, upper_arm.L/R,
  forearm.L/R, hand.L/R, thigh.L/R, foot.L/R.
- 4 Actions на каждого агента: Idle, Walk, Talk, Think.
- Итого 20 анимационных Actions.

ВАЖНО:
Это базовый процедурный риг с жёсткой привязкой отдельных частей тела к костям.
Он подходит для проверки управления персонажами и первого прототипа анимаций.
Для деформации одежды/тела с плавными суставами потребуется skinning/weight painting,
а позы и амплитуды нужно проверить в конкретной версии Blender.
