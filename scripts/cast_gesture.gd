extends SkeletonModifier3D
## Жест рук при ударе поверх ходьбы/бега: проигрывает анимацию «Cast» только для верхней части тела
## (корпус, руки, голова, крылья), ноги продолжают Idle / Walk / Run из AnimationPlayer.
## Обычный удар делает одна рука (левая или правая), вторая остаётся в позе бега/ходьбы;
## добивание комбо ("Both") — обеими руками, как анимация «Cast» целиком.
## Если новый жест начинается, пока не закончился старый, поза плавно перетекает из прежней.
## SkeletonModifier3D применяется после анимации, поэтому мы смешиваем поверх уже готовой позы.

## Кости, которые двигает жест.
const UPPER := [
	"Spine", "Chest", "Neck", "Head",
	"LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
	"RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
	"LeftWing1", "LeftWing2", "RightWing1", "RightWing2",
]
## Время плавного входа и выхода из жеста (с).
const BLEND_IN := 0.07
const BLEND_OUT := 0.14
## Насколько корпус и голова участвуют в жесте одной рукой (крылья — полностью).
const BODY_WEIGHT := {"Spine": 0.5, "Chest": 0.5, "Neck": 0.6, "Head": 0.6}

var _anim: Animation
var _tracks: Array = []   # [индекс дорожки, индекс кости, имя кости, вес, дорожка-источник, зеркалить]
var _by_name := {}        # имя кости -> индекс дорожки
var _time := -1.0
## Какая рука жестикулирует в текущем ударе: "Left", "Right" или "Both".
var side := "Left"
var _last := {}    # кость -> поворот, выставленный в прошлом кадре
var _from := {}    # поза, из которой перетекаем при перезапуске


## Подготовка: взять анимацию «Cast» из AnimationPlayer персонажа.
func setup(player: AnimationPlayer) -> bool:
	var skel := get_skeleton()
	if player == null or skel == null or not player.has_animation("Cast"):
		return false
	_anim = player.get_animation("Cast")
	_tracks.clear()
	for t in _anim.get_track_count():
		if _anim.track_get_type(t) != Animation.TYPE_ROTATION_3D:
			continue
		var bone_name := String(_anim.track_get_path(t).get_concatenated_subnames())
		if bone_name in UPPER:
			var b := skel.find_bone(bone_name)
			if b >= 0:
				_tracks.append([t, b, bone_name, 1.0, t, false])
				_by_name[bone_name] = t
	return not _tracks.is_empty()


## Начать жест. Возвращает длину жеста (с), чтобы подогнать момент выстрела.
func play(which := "") -> float:
	if _anim == null:
		return 0.0
	_from = _last.duplicate() if _time >= 0.0 else {}
	_time = 0.0
	side = which if which != "" else ("Left" if randf() < 0.5 else "Right")
	var other := "Right" if side == "Left" else "Left"
	for e in _tracks:
		var bone_name: String = e[2]
		e[4] = e[0]
		e[5] = false
		if side == "Both":
			e[3] = 1.0
		elif bone_name.contains("Wing"):
			e[3] = 1.0
		elif bone_name.begins_with(other):
			e[3] = 0.0   # вторая рука не двигается
		elif bone_name.begins_with("Right"):
			# Правой рукой повторяем жест левой зеркально — он выразительнее.
			e[3] = 1.0
			e[4] = _by_name.get(bone_name.replace("Right", "Left"), e[0])
			e[5] = e[4] != e[0]
		else:
			e[3] = BODY_WEIGHT.get(bone_name, 1.0)
			# Корпус поворачиваем в сторону жестикулирующей руки.
			e[5] = side == "Right"
	return _anim.length


func _process_modification_with_delta(delta: float) -> void:
	if _anim == null or _time < 0.0:
		return
	_time += delta
	var length := _anim.length
	if _time >= length:
		_time = -1.0
		_last.clear()
		return
	var w := minf(_time / BLEND_IN, 1.0) * minf((length - _time) / BLEND_OUT, 1.0)
	var skel := get_skeleton()
	_last.clear()
	for e in _tracks:
		var bw: float = w * e[3]
		if bw <= 0.0 and not (_from.has(e[1]) and _time < BLEND_IN):
			continue
		var q: Quaternion = _anim.rotation_track_interpolate(e[4], _time)
		if e[5]:
			q = Quaternion(q.x, -q.y, -q.z, q.w)
		var b: int = e[1]
		var r := skel.get_bone_pose_rotation(b).slerp(q, bw)
		if _from.has(b) and _time < BLEND_IN:
			r = (_from[b] as Quaternion).slerp(r, _time / BLEND_IN)
		skel.set_bone_pose_rotation(b, r)
		_last[b] = r
