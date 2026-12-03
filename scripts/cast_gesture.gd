extends SkeletonModifier3D
## Жест рук при ударе поверх ходьбы/бега: проигрывает анимацию «Cast» только для верхней части тела
## (корпус, руки, голова, крылья), ноги продолжают Idle / Walk / Run из AnimationPlayer.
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

var _anim: Animation
var _tracks: Array = []   # пары [индекс дорожки, индекс кости]
var _time := -1.0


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
				_tracks.append([t, b])
	return not _tracks.is_empty()


## Начать жест. Возвращает длину жеста (с), чтобы подогнать момент выстрела.
func play() -> float:
	if _anim == null:
		return 0.0
	_time = 0.0
	return _anim.length


func _process_modification_with_delta(delta: float) -> void:
	if _anim == null or _time < 0.0:
		return
	_time += delta
	var length := _anim.length
	if _time >= length:
		_time = -1.0
		return
	var w := minf(_time / BLEND_IN, 1.0) * minf((length - _time) / BLEND_OUT, 1.0)
	var skel := get_skeleton()
	for pair in _tracks:
		var q: Quaternion = _anim.rotation_track_interpolate(pair[0], _time)
		var b: int = pair[1]
		skel.set_bone_pose_rotation(b, skel.get_bone_pose_rotation(b).slerp(q, w))
