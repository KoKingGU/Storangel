Hades-style arena: "Overgrown temple courtyard"
==================================================

Renders/Arena_BG.png       background layer (floor, walls, architecture, abyss) - drawn BEHIND characters
Renders/Arena_FG.png       foreground layer with transparency (foliage framing) - drawn OVER characters
Renders/Arena_Preview.png  everything combined (for reference only)
Renders/Sprites/*.png      interactive objects: vases (breakable), spike trap "active" state
Arena_Collision.glb        invisible 3D collision: floor, walls, cliff edges, obstacles, entrance ramp
                           + empties: PlayerSpawn, EnemySpawn_0..5, RewardSpawn, ExitDoor_Trigger, SpikeTrap_0..1
Arena_Layout.json          camera parameters, pixels-per-meter, positions of all props/markers (Blender and Godot coords)
HadesArena.blend           source scene (toon shader, ink outlines, fixed iso camera)

How it fits together (same idea as Hades):
- The camera is orthographic with a FIXED angle: pitch 35 deg down, yaw 45 deg (Godot rotation -35, 45, 0).
- 1 m in the world = 77.58 px in the images. Background image centre = world point image_center_world_godot.
- Collision meshes are named with the "-convcolonly" suffix: Godot imports them as invisible StaticBody3D colliders.
- Characters are real 3D (or pre-rendered sprites) moving on that collision; the BG image sits behind them,
  the FG image on top. Vases are separate sprites placed at their 3D positions so they can break.
