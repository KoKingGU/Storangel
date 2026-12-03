"""Небольшой набор инструментов для процедурных существ в Blender (враги подземелья).

Существо собирается из простых форм (эллипсоиды, конусы, «пучки шерсти»), каждая форма
привязана к кости. Всё сливается в один меш со скелетом (скиннинг), анимации задаются
ключевыми позами: углы поворота костей в осях арматуры (X — вбок, Y — назад, Z — вверх;
существо смотрит в −Y, то есть в +Z в Godot).

Знаки углов (для кости, которая смотрит вниз, например нога или рука):
  rx < 0 — вперёд, rx > 0 — назад;  для кости вперёд/вверх: rx > 0 — опустить (кивнуть) вниз.
  ry — наклон вбок, rz — поворот вокруг вертикали (+ — к левому боку существа, +X).
Суффиксы _L / _R: левая сторона существа — +X. Функция sym() зеркалит позу для правой стороны.
"""
import math

import bpy  # bpy первым: в pip-модуле bmesh доступен только после него
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector

FPS = 30


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS


def _look_matrix(direction):
    """Поворот, переводящий ось +Z в direction."""
    d = Vector(direction).normalized()
    return d.to_track_quat("Z", "Y").to_matrix().to_4x4()


class Creature:
    def __init__(self, name, palette):
        self.name = name
        self.bm = bmesh.new()
        self.dl = self.bm.verts.layers.deform.verify()
        self.bones = []          # (name, head, tail, parent)
        self.bone_index = {}
        self.mat_names = list(palette.keys())
        self.palette = palette
        self.rig = None
        self.mesh_obj = None
        # Ноги для IK: имя -> (бедро, голень, стопа или None). Стопа ставится на землю,
        # бедро и голень поворачиваются в плоскости ноги (см. _solve_leg).
        self.legs = {}

    # ------------------------------------------------------------ скелет
    def bone(self, name, head, tail, parent=None):
        self.bone_index[name] = len(self.bones)
        self.bones.append((name, Vector(head), Vector(tail), parent))

    def bone_info(self, name):
        return self.bones[self.bone_index[name]]

    # ------------------------------------------------------------ формы
    def _finish(self, verts, bone, mat, smooth, soft):
        verts = [v for v in verts if v.is_valid]
        faces = set()
        for v in verts:
            faces.update(v.link_faces)
        mi = self.mat_names.index(mat)
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
        bi = self.bone_index[bone]
        _, h, t, parent = self.bones[bi]
        pi = self.bone_index.get(parent) if (soft and parent) else None
        axis = t - h
        L2 = max(axis.length_squared, 1e-6)
        for v in verts:
            w = 1.0
            if pi is not None:
                s = (v.co - h).dot(axis) / L2
                if s < soft:
                    w = max(0.35, min(1.0, 0.5 + 0.5 * s / soft))
            v[self.dl][bi] = w
            if w < 1.0:
                v[self.dl][pi] = 1.0 - w
        return verts

    def blob(self, bone, mat, center, radii, rot=(0, 0, 0), seg=14, rings=9, smooth=True, soft=0.0):
        m = (Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
             @ Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0)))
        r = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=1.0, matrix=m)
        return self._finish(r["verts"], bone, mat, smooth, soft)

    def limb(self, bone, mat, p1, p2, r1, r2, seg=10, smooth=True, soft=0.3, flat=1.0):
        p1, p2 = Vector(p1), Vector(p2)
        d = p2 - p1
        m = (Matrix.Translation((p1 + p2) / 2) @ _look_matrix(d)
             @ Matrix.Diagonal((1.0, flat, 1.0, 1.0)))
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg,
                                  radius1=r1, radius2=r2, depth=d.length, matrix=m)
        return self._finish(r["verts"], bone, mat, smooth, soft)

    def spike(self, bone, mat, base, tip, r, seg=6, flat=1.0, smooth=False, twist=0.0, normal=None):
        base, tip = Vector(base), Vector(tip)
        d = tip - base
        if normal is not None:
            z = d.normalized()
            y = Vector(normal) - z * Vector(normal).dot(z)
            if y.length < 1e-4:
                y = z.orthogonal()
            y.normalize()
            x = y.cross(z)
            rot = Matrix((x, y, z)).transposed().to_4x4()
        else:
            rot = _look_matrix(d) @ Matrix.Rotation(twist, 4, "Z")
        m = Matrix.Translation((base + tip) / 2) @ rot @ Matrix.Diagonal((1.0, flat, 1.0, 1.0))
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=True, segments=seg,
                                    radius1=r, radius2=0.0, depth=d.length, matrix=m)
        return self._finish(res["verts"], bone, mat, smooth, 0.0)

    def tuft(self, bone, mat, base, direction, length, width, flat=0.3, smooth=True, normal=None):
        """Пучок шерсти — приплюснутый остроконечный «лист» (normal — куда смотрит его плоская сторона)."""
        d = Vector(direction).normalized()
        if normal is None:
            normal = Vector((0, 0, 1)) if abs(d.z) < 0.8 else Vector((0, 1, 0))
        return self.spike(bone, mat, base, Vector(base) + d * length, width, seg=6, flat=flat, smooth=smooth,
                          normal=normal)

    def box(self, bone, mat, center, size, rot=(0, 0, 0), smooth=False):
        m = (Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
             @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        return self._finish(r["verts"], bone, mat, smooth, 0.0)

    def mirror(self, fn, *args, **kw):
        """Вызвать форму для левой стороны (+X) и зеркально для правой: имена _L → _R."""
        fn(*args, **kw)
        def mx(a):
            if isinstance(a, str):
                return a.replace("_L", "_R")
            if isinstance(a, (tuple, list, Vector)) and len(a) == 3 and all(isinstance(x, (int, float)) for x in a):
                return (-a[0], a[1], a[2])
            return a
        args2 = [mx(a) for a in args]
        kw2 = {k: (mx(v) if k not in ("radii", "rot", "size") else v) for k, v in kw.items()}
        if "rot" in kw:
            r = kw["rot"]
            kw2["rot"] = (r[0], -r[1], -r[2])
        fn(*args2, **kw2)

    # ------------------------------------------------------------ сборка
    def build(self):
        scene = bpy.context.scene
        coll = scene.collection
        arm = bpy.data.armatures.new(self.name + "Rig")
        rig = bpy.data.objects.new(self.name + "Rig", arm)
        coll.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        ebs = {}
        for name, h, t, parent in self.bones:
            eb = arm.edit_bones.new(name)
            eb.head, eb.tail = h, t
            eb.roll = 0.0
            if parent:
                eb.parent = ebs[parent]
                eb.use_connect = False
            ebs[name] = eb
        bpy.ops.object.mode_set(mode="OBJECT")
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"

        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, me)
        coll.objects.link(obj)
        for name, *_ in self.bones:
            obj.vertex_groups.new(name=name)
        for mname in self.mat_names:
            hexcol = self.palette[mname]
            rgb = [srgb_to_lin(int(hexcol[i:i + 2], 16) / 255.0) for i in (0, 2, 4)]
            m = bpy.data.materials.new(self.name + "_" + mname)
            m.diffuse_color = (*rgb, 1.0)
            m.use_backface_culling = False
            if m.node_tree is None:
                m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.8
            me.materials.append(m)
        obj.parent = rig
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        self.rig = rig
        self.mesh_obj = obj
        rig.animation_data_create()
        return rig, obj

    # ------------------------------------------------------------ анимации
    def _rest_q(self, bname):
        return self.rig.data.bones[bname].matrix_local.to_quaternion()

    def _solve_leg(self, upper, lower, foot, offset, foot_pitch=0.0):
        """2-звенная IK в плоскости ноги: щиколотка (хвост голени) — в точку покоя + offset."""
        rig = self.rig
        bpy.context.view_layer.update()
        b1, b2 = rig.data.bones[upper], rig.data.bones[lower]
        par = rig.pose.bones[upper].parent
        if par is not None:
            pdelta = par.matrix.to_quaternion() @ par.bone.matrix_local.to_quaternion().inverted()
        else:
            pdelta = Quaternion()
        H = rig.pose.bones[upper].head.copy()
        T = b2.tail_local + Vector(offset)
        v = pdelta.inverted() @ (T - H)
        r1 = b1.tail_local - b1.head_local
        r2 = b2.tail_local - b2.head_local
        L1, L2 = r1.length, r2.length
        # колено в покое — с какой стороны от линии бедро-щиколотка
        rest_v = b2.tail_local - b1.head_local
        side = 1.0 if (rest_v.y * r1.z - rest_v.z * r1.y) > 0 else -1.0
        vy, vz = v.y, v.z
        d = max(abs(L1 - L2) + 1e-4, min(L1 + L2 - 1e-4, math.hypot(vy, vz)))
        base = math.atan2(vz, vy)
        cos_a = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)
        a = math.acos(max(-1.0, min(1.0, cos_a)))
        # знак угла выбираем так, чтобы колено было с той же стороны, что и в покое
        k_ang = base + side * a
        ky, kz = L1 * math.cos(k_ang), L1 * math.sin(k_ang)
        ey, ez = d * math.cos(base), d * math.sin(base)
        ang1 = k_ang - math.atan2(r1.z, r1.y)
        ang2 = math.atan2(ez - kz, ey - ky) - math.atan2(r2.z, r2.y) - ang1
        for bname, ang in ((upper, ang1), (lower, ang2)):
            rq = self._rest_q(bname)
            w = Quaternion((1, 0, 0), ang)
            rig.pose.bones[bname].rotation_quaternion = rq.inverted() @ w @ rq
        if foot:
            ppitch = pdelta.to_euler("XYZ").x
            rq = self._rest_q(foot)
            w = Quaternion((1, 0, 0), -(ang1 + ang2) - ppitch + math.radians(foot_pitch))
            rig.pose.bones[foot].rotation_quaternion = rq.inverted() @ w @ rq

    def action(self, name, keys, loop=False, plant=True):
        """keys: [(кадр, {кость: (rx, ry, rz) в градусах, "loc": {кость: (x, y, z) м},
        "ik": {нога: (dx, dy, dz[, наклон стопы])}})].
        plant=True — ноги, не заданные явно, стоят на месте (IK), иначе — FK."""
        rig = self.rig
        act = bpy.data.actions.new(name)
        rig.animation_data.action = act
        prev = {}
        for f, spec in keys:
            for pb in rig.pose.bones:
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.location = (0, 0, 0)
            for bname, val in spec.items():
                if bname == "ik":
                    continue
                if bname == "loc":
                    for b2, off in val.items():
                        rq = self._rest_q(b2)
                        rig.pose.bones[b2].location = rq.inverted() @ Vector(off)
                    continue
                rq = self._rest_q(bname)
                w = Euler([math.radians(a) for a in val], "XYZ").to_quaternion()
                rig.pose.bones[bname].rotation_quaternion = rq.inverted() @ w @ rq
            ik = spec.get("ik", {})
            for leg, (up, lo, ft) in self.legs.items():
                if up in spec:
                    continue
                if leg in ik or plant:
                    o = ik.get(leg, (0, 0, 0))
                    self._solve_leg(up, lo, ft, o[:3], o[3] if len(o) > 3 else 0.0)
            for pb in rig.pose.bones:
                q = pb.rotation_quaternion.copy()
                if pb.name in prev and prev[pb.name].dot(q) < 0:
                    q.negate()
                    pb.rotation_quaternion = q
                prev[pb.name] = q
                pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
                pb.keyframe_insert("location", frame=f, group=pb.name)
        act.frame_range = (keys[0][0], keys[-1][0])
        act.use_frame_range = True
        act.use_cyclic = loop
        act.use_fake_user = True
        return act

    def export(self, blend_path, glb_path, default_action):
        rig, obj = self.rig, self.mesh_obj
        act = bpy.data.actions[default_action]
        rig.animation_data.action = act
        bpy.context.scene.frame_set(0)
        bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
        for o in bpy.context.scene.objects:
            o.select_set(o in (rig, obj))
        bpy.ops.export_scene.gltf(
            filepath=glb_path, export_format="GLB", use_selection=True,
            export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
            export_apply=False, export_skins=True, export_morph=False, export_yup=True,
        )
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print("%s OK: %d verts, %d tris, %d bones, %d actions" % (
            self.name, len(obj.data.vertices), tris, len(rig.data.bones), len(bpy.data.actions)))


def sym(base, rx, ry=0.0, rz=0.0, rx_r=None):
    """Поза пары костей base_L / base_R: правая — зеркало левой (или своё rx_r)."""
    return {base + "_L": (rx, ry, rz), base + "_R": (rx if rx_r is None else rx_r, -ry, -rz)}


def merge(*dicts):
    out = {}
    for d in dicts:
        for k, v in d.items():
            if k == "loc":
                out.setdefault("loc", {}).update(v)
            else:
                out[k] = v
    return out


def cycle(n_keys, frames, fn):
    """Зацикленная анимация: fn(фаза 0..1) -> поза; последний ключ = первому."""
    keys = []
    for i in range(n_keys + 1):
        ph = (i % n_keys) / n_keys
        keys.append((round(frames * i / n_keys), fn(ph)))
    return keys


def s(ph, off=0.0):
    return math.sin(2 * math.pi * (ph + off))


def c(ph, off=0.0):
    return math.cos(2 * math.pi * (ph + off))


def render_sheet(creature, shots, out_png, size=320, cam_dist=4.0, cam_h=1.0, look_h=0.8, yaw=-40.0):
    """Превью: shots = [(действие, кадр)] -> сетка картинок (Cycles на CPU)."""
    import os
    import tempfile
    from PIL import Image
    sc = bpy.context.scene
    rig = creature.rig
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    sc.collection.objects.link(cam)
    target = Vector((0, 0, look_h))
    a = math.radians(yaw)
    cam.location = Vector((math.sin(a) * cam_dist, -math.cos(a) * cam_dist, cam_h))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sun = bpy.data.objects.new("PreviewSun", bpy.data.lights.new("PreviewSun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.27, 0.32, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.world = world
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
    ground = bpy.context.active_object
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.cycles.device = "CPU"
    sc.render.resolution_x = size
    sc.render.resolution_y = size
    tmp = tempfile.mkdtemp()
    imgs = []
    for i, (an, fr) in enumerate(shots):
        rig.animation_data.action = bpy.data.actions[an]
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(tmp, "%02d.png" % i)
        bpy.ops.render.render(write_still=True)
        imgs.append(Image.open(sc.render.filepath).convert("RGB"))
    cols = min(4, len(imgs))
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * size, rows * size))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % cols) * size, (i // cols) * size))
    sheet.save(out_png)
    for o in (cam, sun, ground):
        bpy.data.objects.remove(o)
