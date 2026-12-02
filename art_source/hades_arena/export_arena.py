"""Storangel: переносит арену из HadesArena.blend (Art, Blender 5.3) в формат игры.

Что делает:
- берёт 3D-модель арены (коллекции BG_Static, Vegetation, Props_Breakable, Collision, Markers);
  фон для отдельного рендера (облака, бездна, лучи света, рамка из листвы FG_Foliage) не нужен —
  в игре вокруг настоящий мир;
- убирает обводку-«оболочку» (Solidify «Ink»): контуры в игре рисует общий шейдер;
- цвет каждого материала переносит в цвета вершин и ставит материал M_Stylized,
  чтобы арена шла через общий toon-шейдер и общую палитру игры;
  светящиеся материалы (огонь, портал, знак) остаются светящимися;
- добавляет каменную дорожку-мост от конца тропинки к лестнице арены (+ невидимые стенки);
- маркеры переименовывает с префиксом Arena_ (чтобы не путать с PlayerSpawn стартовой зоны);
- экспортирует assets/arena/hades_arena.glb.

Запуск (нужен Blender 5.3 или pip-пакет bpy 5.3):
    python export_arena.py <HadesArena.blend> <out.glb>
"""
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

src, out = sys.argv[-2], sys.argv[-1]
# Встроенные в .blend скрипты НЕ запускаем.
bpy.ops.wm.open_mainfile(filepath=src, load_ui=False, use_scripts=False)

KEEP = {"BG_Static", "Vegetation", "Props_Breakable", "Collision", "Markers"}
DROP_OBJECTS = {"BackGround"}  # плоскость травы под рендер; в игре земля своя (GroundSlab остаётся)

for o in list(bpy.data.objects):
    cols = {c.name for c in o.users_collection}
    if not (cols & KEEP) or o.name in DROP_OBJECTS or o.type not in {"MESH", "EMPTY"}:
        bpy.data.objects.remove(o, do_unlink=True)

for o in bpy.data.objects:
    if o.type == "EMPTY" and "Markers" in {c.name for c in o.users_collection}:
        o.name = "Arena_" + o.name


def remove_blocks_before_stairs():
    """Убирает каменные блоки обрыва, которые торчат перед нижними ступенями лестницы
    (там, где дорожка подходит к арене). Просьба Art: «убери камень перед лестницей»."""
    o = bpy.data.objects.get("Cliffs")
    if o is None:
        return
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, doomed = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        comp, stack = [], [v]
        seen.add(v)
        while stack:
            a = stack.pop()
            comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        pts = [o.matrix_world @ x.co for x in comp]
        cx = sum(p.x for p in pts) / len(pts)
        ymax = max(p.y for p in pts)
        zmax = max(p.z for p in pts)
        # Лестница: x 0..4.6, низ у y = -12.8; верх дорожки на z = -2.5.
        if -0.2 < cx < 4.6 and ymax < -11.0 and zmax > -2.6:
            doomed.extend(comp)
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    print("removed stair blocks, verts:", len(doomed))


remove_blocks_before_stairs()


def base_color(mat):
    """Основной цвет материала из нод toon-шейдера Art (первая нода Mix, вход A)."""
    nt = mat.node_tree
    if nt is None:
        return (0.8, 0.8, 0.8), False
    mix = nt.nodes.get("Смешать") or nt.nodes.get("Mix")
    if mix is not None:
        for i in mix.inputs:
            if i.type == "RGBA" and not i.is_linked:
                c = tuple(i.default_value)[:3]
                if max(c) > 0.0:
                    return c, False
    # Только излучение (огонь, портал…)
    for n in nt.nodes:
        if n.type == "EMISSION":
            c = n.inputs["Color"]
            if not c.is_linked:
                return tuple(c.default_value)[:3], True
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return tuple(n.inputs["Base Color"].default_value)[:3], False
    return (0.8, 0.8, 0.8), False


def uses_attribute(mat):
    return mat.node_tree is not None and any(n.type == "ATTRIBUTE" for n in mat.node_tree.nodes)


GAMMA = 1.0


def gamma(c):
    """Цвета пишутся как есть (линейные, как в материалах Blender). Шейдер игры
    повторяет материалы Art (тень/полутень/свет, пятна), поэтому подгонка не нужна (GAMMA = 1).
    Раньше, со старым toon-шейдером, здесь стояло 1.5."""
    return tuple(max(0.0, x) ** GAMMA for x in c)


def set_active_color(me):
    names = [a.name for a in me.color_attributes]
    i = names.index("Palette")
    me.color_attributes.active_color_index = i
    me.color_attributes.render_color_index = i


M_STYL = bpy.data.materials.new("M_Stylized")
glow_mats = {}


def glow_material(name, color):
    if name not in glow_mats:
        m = bpy.data.materials.new("Glow_" + name)
        m.use_nodes = True
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*color, 1.0)
        p.inputs["Emission Color"].default_value = (*color, 1.0)
        p.inputs["Emission Strength"].default_value = 2.0
        glow_mats[name] = m
    return glow_mats[name]


for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    for m in list(o.modifiers):
        if m.type == "SOLIDIFY":
            o.modifiers.remove(m)
    if o.name.endswith("-convcolonly"):
        continue
    me = o.data
    slots = [s.material for s in o.material_slots]
    info = [base_color(m) if m else ((0.8, 0.8, 0.8), False) for m in slots]
    old = me.color_attributes.get("Col")
    old_vals = None
    if old is not None:
        old_vals = [tuple(d.color)[:3] for d in old.data]
        old_domain = old.domain
    col = me.color_attributes.new("Palette", "FLOAT_COLOR", "CORNER")
    for poly in me.polygons:
        mi = min(poly.material_index, len(info) - 1) if info else 0
        c, glow = info[mi] if info else ((0.8, 0.8, 0.8), False)
        mat = slots[mi] if slots else None
        for li in poly.loop_indices:
            cc = c
            if old_vals is not None and mat is not None and uses_attribute(mat):
                ov = old_vals[li] if old_domain == "CORNER" else old_vals[me.loops[li].vertex_index]
                cc = tuple(a * b for a, b in zip(c, ov))
            col.data[li].color = (*gamma(cc), 1.0)
    if old is not None:
        me.color_attributes.remove(me.color_attributes.get("Col"))
    set_active_color(me)
    # Материалы: обычные -> M_Stylized, светящиеся -> Glow_<имя>.
    new_slots = []
    for m, (c, glow) in zip(slots, info):
        new_slots.append(glow_material(m.name, c) if (m and glow) else M_STYL)
    for i, m in enumerate(new_slots):
        o.material_slots[i].material = m

# ---------------------------------------------------------------- дорожка к лестнице
# Лестница арены внизу: x 0.6..3.8, y = -12.8, верх ступени z = -2.5.
# Дорожка идёт на запад (к острову) вдоль южной стороны арены.
X0, X1 = -13.5, 4.6
Y0, Y1 = -16.0, -12.8
TOP = -2.5
STONE = (0.47, 0.40, 0.27)   # чуть темнее камня арены — дорожка не спорит с ареной
ROCK = (0.57, 0.507, 0.674)  # как CliffRock (скалы под ареной)


def add_box(bm, colattr, mn, mx, color):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    vs = ret["verts"]
    c = (Vector(mn) + Vector(mx)) / 2
    s = Vector(mx) - Vector(mn)
    for v in vs:
        v.co = Vector((c.x + v.co.x * s.x, c.y + v.co.y * s.y, c.z + v.co.z * s.z))
    for f in {f for v in vs for f in v.link_faces}:
        for loop in f.loops:
            loop[colattr] = (*gamma(color), 1.0)


def mesh_obj(name, build, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    colattr = bm.loops.layers.float_color.new("Palette")
    build(bm, colattr)
    bm.to_mesh(me)
    bm.free()
    set_active_color(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        me.materials.append(mat)
    return o


def build_causeway(bm, ca):
    # Плиты дорожки (чуть разной высоты — как каменная кладка).
    x = X0
    k = 0
    while x < X1 - 0.01:
        w = min(1.6, X1 - x)
        dz = 0.03 if k % 2 else 0.0
        shade = 1.0 if k % 2 else 0.93
        add_box(bm, ca, (x + 0.04, Y0, TOP - 0.35), (x + w - 0.04, Y1, TOP + dz),
                tuple(c * shade for c in STONE))
        x += w
        k += 1
    # Каменная опора под дорожкой (уходит вниз, как скала острова).
    add_box(bm, ca, (X0, Y0 + 0.3, TOP - 6.5), (X1, Y1 - 0.3, TOP - 0.35), ROCK)
    # Бортики по краям.
    add_box(bm, ca, (X0, Y0 - 0.1, TOP), (X1, Y0 + 0.25, TOP + 0.35), tuple(c * 0.85 for c in STONE))
    add_box(bm, ca, (X0, Y1 - 0.25, TOP), (0.4, Y1 + 0.1, TOP + 0.35), tuple(c * 0.85 for c in STONE))


mesh_obj("Causeway", build_causeway, M_STYL)


def collider(name, mn, mx):
    def b(bm, ca):
        add_box(bm, ca, mn, mx, (1, 1, 1))
    mesh_obj(name + "-convcolonly", b, None)


# Пандус лестницы: родной коллайдер заканчивается чуть ниже пола арены (игрок упирался
# в край пола на 0.26 м). Добавляем гладкий клин от дорожки до пола.
def build_wedge(bm, ca):
    pts = [(0.6, -13.0, TOP), (3.8, -13.0, TOP), (0.6, -10.0, 0.02), (3.8, -10.0, 0.02),
           (0.6, -9.3, 0.02), (3.8, -9.3, 0.02), (0.6, -9.3, TOP), (3.8, -9.3, TOP)]
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])


mesh_obj("StairRamp-convcolonly", build_wedge, None)
collider("CausewayFloor", (X0, Y0, TOP - 1.0), (X1, Y1, TOP))
collider("CausewayWallS", (X0, Y0 - 0.4, TOP), (X1 + 0.5, Y0, TOP + 2.5))
collider("CausewayWallN", (X0 + 2.5, Y1, TOP), (-0.1, Y1 + 0.4, TOP + 2.5))
collider("CausewayWallE", (X1, Y0, TOP), (X1 + 0.4, Y1 + 0.3, TOP + 2.5))

bpy.ops.export_scene.gltf(
    filepath=out,
    export_format="GLB",
    use_selection=False,
    export_apply=True,
    export_yup=True,
    export_lights=False,
    export_cameras=False,
    export_vertex_color="ACTIVE",
    export_all_vertex_colors=False,
)
print("exported", out)
