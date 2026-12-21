"""Two-room world for the MuJoCo simulator, with scenarios: people, a dog, patrols.

The shell is fixed: two rooms with a doorway, real-room proportions (2.4m walls, a
0.76m doorway), furniture. Scenarios add dynamic objects — adults (1.75m), children
(1m), a dog — as mocap bodies that can hold a pose or pace a patrol loop. The robot
is proportioned like the RaspTank (30cm long, 20cm wide, camera at 15cm).

The world is generated from the scenario definition, so new scenarios are data, not code.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from lancelot_sim.furniture import (
    ASSETS_DIR,
    FRONT_IS_MINUS_Y_DEG,
    furniture_xml,
    load_manifest,
    mesh_assets_xml,
)

# ---------------------------------------------------------------------------
# Dimensions (metres). Rooms are 3m x 3m; walls 10cm thick, 2.4m tall.
# Room A: x in [-1.5, 1.5], y in [-1.5, 1.5]
# Room B: x in [1.5, 4.5],  y in [-1.5, 1.5]
# Doorway: gap in the wall at x=1.5, y in [-0.38, 0.38] (a standard 0.76m door)
# ---------------------------------------------------------------------------

WALL_H = 1.2  # half-height: walls are 2.4m
DOOR_HALF = 0.38  # half-width of the doorway gap
CAMERA_HEIGHT_M = 0.15  # the real camera sits 15cm off the ground
CAMERA_HFOV_DEG = 70.0  # an estimate until measured on the real webcam
CAMERA_WIDTH_PX = 640  # the webcam's frames are 16:9
CAMERA_HEIGHT_PX = 360
# MuJoCo's fovy is vertical, so derive it from the horizontal field of view and the aspect.
CAMERA_VFOV_DEG = math.degrees(
    2 * math.atan(math.tan(math.radians(CAMERA_HFOV_DEG) / 2) * CAMERA_HEIGHT_PX / CAMERA_WIDTH_PX)
)


@dataclass(frozen=True)
class SimObject:
    """A person or animal in the world.

    Patrol waypoints are paced cyclically; an empty patrol means the object holds its pose.
    """

    kind: str  # "adult" | "child" | "dog"
    x: float
    y: float
    patrol: tuple[tuple[float, float], ...] = ()
    speed: float = 0.3  # m/s while patrolling


@dataclass(frozen=True)
class Scenario:
    """A situation to test against: which objects, where the robot starts."""

    name: str
    objects: tuple[SimObject, ...] = ()
    robot_start: tuple[float, float] = (0.0, 0.0)  # x, y — the robot always faces +x
    description: str = ""
    furnished: bool = True  # False: just the shell, for tests of walls and the doorway


# Object proportions: the size of each kind's ray proxy. People get a capsule, the dog a box.
# height/radius in metres, rgba as MuJoCo colour strings (only used if a model has no mesh).
@dataclass(frozen=True)
class ObjectSpec:
    """How a kind of object is drawn and sized: metres, and a MuJoCo colour string."""

    height: float
    radius: float
    rgba: str


OBJECT_SPECS: dict[str, ObjectSpec] = {
    "adult": ObjectSpec(height=1.75, radius=0.18, rgba="0.25 0.35 0.75 1"),  # blue-ish
    "child": ObjectSpec(height=1.0, radius=0.13, rgba="0.8 0.3 0.3 1"),  # red-ish
    "dog": ObjectSpec(height=0.35, radius=0.0, rgba="0.55 0.4 0.25 1"),  # brown; box, not capsule
}


SCENARIOS: dict[str, Scenario] = {
    "bare": Scenario(
        name="bare",
        furnished=False,
        description="The empty shell: two rooms and a doorway, no furniture, nobody home.",
    ),
    "empty": Scenario(
        name="empty",
        description="Just the shell: two rooms, furniture, nobody home. For plain navigation.",
    ),
    "adult_in_room_b": Scenario(
        name="adult_in_room_b",
        objects=(
            SimObject(kind="adult", x=3.3, y=0.8, patrol=((3.3, 0.8), (3.3, -0.8)), speed=0.4),
        ),
        description="An adult pacing slowly in room B. For 'find/follow the adult'.",
    ),
    "child_in_doorway": Scenario(
        name="child_in_doorway",
        objects=(
            SimObject(kind="child", x=1.5, y=0.3, patrol=((1.5, 0.3), (1.5, -0.3)), speed=0.2),
        ),
        description=(
            "A child loitering right in the doorway. The hard case for 'go to the other room'."
        ),
    ),
    "dog_in_room_a": Scenario(
        name="dog_in_room_a",
        objects=(
            SimObject(
                kind="dog",
                x=0.6,
                y=0.55,
                patrol=((0.6, 0.55), (0.6, -0.55), (-0.6, -0.55), (-0.6, 0.55)),
                speed=0.5,
            ),
        ),
        description="A dog trotting a loop in room A. For 'ignore the dog'.",
    ),
    "child_and_adult": Scenario(
        name="child_and_adult",
        objects=(
            SimObject(kind="child", x=0.7, y=-0.6, patrol=((0.7, -0.6), (0.7, 0.4)), speed=0.25),
            SimObject(kind="adult", x=3.4, y=0.5, patrol=((3.4, 0.5), (3.4, -0.6)), speed=0.35),
        ),
        description="Child pacing in room A, adult in room B. The discrimination test.",
    ),
}

DEFAULT_SCENARIO = "child_and_adult"


WALL_RGBA = "1 0.93 0.8 1"
# Texture repeats: MuJoCo's uniform repeat is 2 / (metres one image covers). Tints keep the floors
# mid-tone.
WOOD_REPEAT = 2 / 3.2
TILE_REPEAT = 2 / 2.4
WALL_REPEAT = 2 / 2.0
WOOD_TINT = "1 1 1 1"
TILE_TINT = "0.7 0.7 0.7 1"

# Geom groups. Everything else is group 0 (always drawn). Full-height walls are group 3, drawn by
# the robot camera. Knee-height stubs are group 4, drawn only by the overhead camera; they don't
# collide and ray casts skip them (`RAY_GEOMGROUP`). The meshes of people and the dog are group 5:
# both cameras draw them and rays skip them, so rays meet only each one's simple proxy (group 1).
WALL_GROUP = 3
STUB_GROUP = 4
BODY_MESH_GROUP = 5
BODY_PROXY_GROUP = 1
STUB_H = 0.4  # stub height in metres
RAY_GEOMGROUP = (1, 1, 1, 1, 0, 0)  # 1 = rays can hit this group; stubs (4) are excluded
ROBOT_VIEW_GROUPS = (1, 0, 0, 1, 0, 1)  # what the robot camera draws
OVERHEAD_VIEW_GROUPS = (1, 0, 0, 0, 1, 1)  # what the overhead camera draws


@dataclass(frozen=True)
class Box:
    """A static box geom: centre and half-sizes in metres."""

    name: str
    x: float
    y: float
    z: float
    half_x: float
    half_y: float
    half_z: float
    rgba: str = WALL_RGBA
    is_wall: bool = False
    material: str = ""

    def xml(self) -> str:
        """The geom element; a wall also gets a knee-height stub copy for the overhead view."""
        mat = f' material="{self.material}"' if self.material else ""
        full = (
            f'    <geom name="{self.name}" type="box" pos="{self.x} {self.y} {self.z}" '
            f'size="{self.half_x} {self.half_y} {self.half_z}" rgba="{self.rgba}"{mat} '
            f'group="{WALL_GROUP}"/>'
        )
        stub = (
            f'    <geom name="{self.name}_stub" type="box" pos="{self.x} {self.y} {STUB_H / 2}" '
            f'size="{self.half_x} {self.half_y} {STUB_H / 2}" rgba="{self.rgba}"{mat} '
            f'group="{STUB_GROUP}" contype="0" conaffinity="0"/>'
        )
        return f"{full}\n{stub}"


def _wall(name: str, x: float, y: float, half_x: float, half_y: float) -> Box:
    return Box(name, x, y, WALL_H, half_x, half_y, WALL_H, is_wall=True, material="wall_mat")


# The divider's two pieces, either side of the doorway (|y| < DOOR_HALF).
_DIVIDER_HALF = (1.5 - DOOR_HALF) / 2
_DIVIDER_Y = DOOR_HALF + _DIVIDER_HALF

# Room A is x -1.5..1.5, room B 1.5..4.5, both y -1.5..1.5; walls are 0.1 m thick.
SHELL = (
    _wall("wall_a_left", -1.55, 0, 0.05, 1.5),
    _wall("wall_a_back", 0, -1.55, 1.5, 0.05),
    _wall("wall_a_front", 0, 1.55, 1.5, 0.05),
    _wall("wall_mid_top", 1.5, _DIVIDER_Y, 0.05, _DIVIDER_HALF),
    _wall("wall_mid_bot", 1.5, -_DIVIDER_Y, 0.05, _DIVIDER_HALF),
    _wall("wall_b_right", 4.55, 0, 0.05, 1.5),
    _wall("wall_b_back", 3, -1.55, 1.5, 0.05),
    _wall("wall_b_front", 3, 1.55, 1.5, 0.05),
)


def _body_mesh_name(mesh_path: str) -> str:
    return Path(mesh_path).stem


def body_meshes_xml(kinds: set[str]) -> str:
    """One `<mesh>` per part of each kind of person or animal in use."""
    models = load_manifest()["models"]
    names = sorted({_body_mesh_name(p["mesh"]) for k in kinds for p in models[k]["parts"]})
    return "\n".join(f'    <mesh name="{n}" file="{n}.obj"/>' for n in names)


def _object_xml(index: int, obj: SimObject) -> str:
    """One mocap body: its mesh, drawn but not hit by rays, and a simple proxy that rays hit.

    The body sits half its height up, so the mesh (standing on z = 0 and facing -y, like the
    furniture) is lowered by that much, and turned so its front faces +x, the way the body's
    yaw points when it walks (`physics._pace`).
    """
    spec = OBJECT_SPECS[obj.kind]
    name = f"obj_{obj.kind}_{index}"
    half_height = spec.height / 2
    if obj.kind == "dog":
        shape = f'type="box" size="0.2 0.08 {half_height}"'
    else:
        shape = f'type="capsule" size="{spec.radius} {half_height - spec.radius}"'
    turn = math.radians(FRONT_IS_MINUS_Y_DEG)
    quat = f"{math.cos(turn / 2):.6f} 0 0 {math.sin(turn / 2):.6f}"
    lines = [f'    <body name="{name}" pos="{obj.x} {obj.y} {half_height}" mocap="true">']
    for part in load_manifest()["models"][obj.kind]["parts"]:
        mesh = _body_mesh_name(part["mesh"])
        rgba = " ".join(f"{v:g}" for v in part["rgba"])
        lines.append(
            f'      <geom name="{name}_{mesh.split("__")[1]}" type="mesh" mesh="{mesh}" '
            f'pos="0 0 {-half_height}" quat="{quat}" rgba="{rgba}" group="{BODY_MESH_GROUP}" '
            'contype="0" conaffinity="0"/>'
        )
    lines.append(
        f'      <geom name="{name}_geom" {shape} rgba="0 0 0 1" group="{BODY_PROXY_GROUP}" '
        'contype="0" conaffinity="0"/>'
    )
    lines.append("    </body>")
    return "\n".join(lines)


@dataclass(frozen=True)
class TexturedMaterial:
    """A material with a repeating texture; `repeat` is as MuJoCo counts it (see the constants)."""

    name: str
    texture: str
    repeat: float
    rgba: str = "1 1 1 1"
    specular: str = "0"
    shininess: str = "0"

    def xml(self) -> str:
        """The `<material>` element."""
        return (
            f'    <material name="{self.name}" texture="{self.texture}" texuniform="true" '
            f'texrepeat="{self.repeat} {self.repeat}" rgba="{self.rgba}" '
            f'specular="{self.specular}" shininess="{self.shininess}" reflectance="0"/>'
        )


MATERIALS = (
    TexturedMaterial("floor_mat", "wood_tex", WOOD_REPEAT, WOOD_TINT, "0.15", "0.2"),
    TexturedMaterial("tile_mat", "tile_tex", TILE_REPEAT, TILE_TINT, "0.2", "0.3"),
    TexturedMaterial("wall_mat", "plaster_tex", WALL_REPEAT),
)


def build_world_xml(scenario: Scenario) -> str:
    """The full MuJoCo XML for the shell plus this scenario's objects."""
    shell = "\n".join(box.xml() for box in SHELL)
    meshes = mesh_assets_xml() if scenario.furnished else ""
    furniture = furniture_xml() if scenario.furnished else ""
    body_meshes = body_meshes_xml({o.kind for o in scenario.objects})
    materials = "\n".join(m.xml() for m in MATERIALS)
    meshdir, texturedir = ASSETS_DIR / "meshes", ASSETS_DIR / "textures"
    objects = "\n".join(_object_xml(i, o) for i, o in enumerate(scenario.objects))
    rx, ry = scenario.robot_start
    cam_z = CAMERA_HEIGHT_M - 0.05  # the robot body's centre is 0.05 m up
    return f"""
<mujoco>
  <compiler angle="radian" meshdir="{meshdir}" texturedir="{texturedir}"/>
  <option timestep="0.05" gravity="0 0 -9.81"/>
  <visual>
    <headlight ambient="0.12 0.12 0.12" diffuse="0.1 0.1 0.1" specular="0 0 0"/>
    <quality shadowsize="4096"/>
    <map znear="0.01" shadowclip="3"/>
  </visual>
  <asset>
    <texture name="wood_tex" type="2d" file="wood_floor.png"/>
    <texture name="tile_tex" type="2d" file="kitchen_tiles.png"/>
    <texture name="plaster_tex" type="2d" file="painted_plaster.png"/>
    <!-- wood image covers 3.2 m (16 planks of 0.2 m), tile image 2.4 m (8 tiles of 0.3 m) -->
{materials}
{meshes}
{body_meshes}
  </asset>
  <worldbody>
    <!-- One warm ceiling light per room at 2.3 m, plus daylight from a window on room A's side -->
    <light name="ceiling_a" pos="0 0 2.3" dir="0 0 -1" cutoff="180" directional="false"
           castshadow="true" attenuation="1 0 0.12" diffuse="0.9 0.82 0.7" specular="0.1 0.1 0.1"/>
    <light name="ceiling_b" pos="3 0 2.3" dir="0 0 -1" cutoff="180" directional="false"
           castshadow="true" attenuation="1 0 0.12" diffuse="0.9 0.82 0.7" specular="0.1 0.1 0.1"/>
    <light name="window_a" pos="-1.4 0 2.2" dir="1 0.1 -2" directional="true"
           castshadow="true" diffuse="0.3 0.34 0.4" specular="0 0 0"/>
    <!-- Overhead 'god view' camera: looks straight down, world +x right, +y up -->
    <camera name="overhead" pos="1.5 0 6" xyaxes="1 0 0 0 1 0" fovy="50"/>
    <geom name="floor_a" type="plane" pos="0 0 0" size="1.5 1.5 0.1" material="floor_mat"/>
    <geom name="floor_b" type="plane" pos="3 0 0" size="1.5 1.5 0.1" material="tile_mat"/>
{shell}
    <!-- Furniture: living room (A) and kitchen-diner (B) -->
{furniture}
    <!-- Scenario objects (people, animals): mocap bodies, moved by the sim stepper -->
{objects or "    <!-- none -->"}
    <!-- The robot: 30 cm long, 20 cm wide, faces +x -->
    <body name="robot" pos="{rx} {ry} 0.05">
      <freejoint/>
      <geom name="robot_body" type="box" size="0.15 0.1 0.05" rgba="0.2 0.7 0.2 1"/>
      <camera name="robot_cam" pos="0.16 0 {cam_z}" xyaxes="0 -1 0 0 0 1" fovy="{CAMERA_VFOV_DEG}"/>
    </body>
  </worldbody>
</mujoco>
"""


__all__ = [
    "CAMERA_HEIGHT_M",
    "CAMERA_HEIGHT_PX",
    "CAMERA_HFOV_DEG",
    "CAMERA_VFOV_DEG",
    "CAMERA_WIDTH_PX",
    "DEFAULT_SCENARIO",
    "OBJECT_SPECS",
    "OVERHEAD_VIEW_GROUPS",
    "RAY_GEOMGROUP",
    "ROBOT_VIEW_GROUPS",
    "SCENARIOS",
    "Scenario",
    "SimObject",
    "build_world_xml",
]
