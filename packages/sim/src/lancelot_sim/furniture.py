"""The furnished rooms: where each imported model stands, and the MuJoCo XML for it.

Room A is a living room (x -1.5..1.5), room B a kitchen-diner (x 1.5..4.5), both y -1.5..1.5.
Models come from `assets/manifest.json`: each has parts (one mesh and one colour each) standing
on z = 0, centred on x and y, with the front facing -y. A placement gives the heading the front
should face (degrees, 0 = +x, counter-clockwise); the body's yaw is that heading plus 90.

Furniture is in geom group 0: the robot camera sees it and ultrasonic rays hit it. It has no
collision of its own; the robot is stopped by the same ray casts, as at walls.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any

ASSETS_DIR = Path(str(files("lancelot_sim") / "assets"))
FRONT_IS_MINUS_Y_DEG = 90.0  # yaw = heading + this, as imported models face -y
RUG_MAX_HEIGHT_M = 0.05  # floor coverings can be driven over
# Every solid piece gets an undrawn proxy box over its footprint, floor to min(height, 0.4 m),
# so the robot and the ultrasonic meet it from every side. Rays at 5 cm would otherwise slip
# between feet and legs. Tables and chairs keep open legs (the robot fits under them); the rug is
# flat, the TV sits on its stand and the upper cabinets hang above the robot.
OPEN_UNDERNEATH = frozenset(
    {
        "table",
        "tableCoffee",
        "chairCushion",
        "rugRectangle",
        "televisionModern",
        "kitchenCabinetUpper",
    }
)
PROXY_MAX_HEIGHT_M = 0.4
PROXY_GROUP = 1  # rays hit it (RAY_GEOMGROUP) but neither camera draws it


@dataclass(frozen=True)
class Placement:
    """One piece of furniture: a model standing at x, y (and z if it sits on something)."""

    name: str
    model: str
    x: float
    y: float
    heading_deg: float = 0.0  # the direction its front faces
    z: float = 0.0

    @property
    def yaw_rad(self) -> float:
        """The body's rotation about z."""
        return math.radians(self.heading_deg + FRONT_IS_MINUS_Y_DEG)


# Wall inner faces are at +-1.5 (rooms) and x = 4.5; pieces stand 1-2 cm off them.
FURNITURE: tuple[Placement, ...] = (
    # Room A, living room. The sofa faces +y into the room; the TV stand faces it from the
    # front wall.
    Placement("rug", "rugRectangle", -0.49, -0.2, 0),
    Placement("sofa", "loungeSofa", -0.49, -1.07, 90),
    Placement("coffee_table", "tableCoffee", -1.115, -0.08, 0),
    Placement("tv_stand", "cabinetTelevision", 0.0, 1.27, -90),
    Placement("tv", "televisionModern", 0.0, 1.27, -90, z=0.5425),
    Placement("bookcase", "bookcaseOpen", -1.24, 0.95, 0),
    Placement("floor_lamp", "lampRoundFloor", 1.2, -1.3),
    Placement("plant", "pottedPlant", 1.2, 1.3),
    # Room B, kitchen-diner. The run on the right wall faces -x; the chairs are pushed in under
    # the table, facing it (+y).
    Placement("fridge", "kitchenFridge", 4.2, -1.07, 180),
    Placement("stove", "kitchenStove", 4.04, -0.21, 180),
    Placement("sink", "kitchenSink", 4.05, 0.63, 180),
    Placement("upper_stove", "kitchenCabinetUpper", 4.09, -0.21, 180, z=1.4),
    Placement("upper_sink", "kitchenCabinetUpper", 4.09, 0.63, 180, z=1.4),
    Placement("dining_table", "table", 2.35, 1.09, -90),
    Placement("chair_1", "chairCushion", 1.9, 0.88, 90),
    Placement("chair_2", "chairCushion", 2.35, 0.88, 90),
    Placement("chair_3", "chairCushion", 2.8, 0.88, 90),
)


@cache
def load_manifest() -> dict[str, Any]:
    """The asset manifest: models (size, parts) and textures."""
    manifest: dict[str, Any] = json.loads((ASSETS_DIR / "manifest.json").read_text())
    return manifest


def model_size(model: str) -> tuple[float, float, float]:
    """Width (x), depth (y) and height (z) in metres, at yaw 0 of the mesh."""
    size = load_manifest()["models"][model]["size_m"]
    return float(size["width"]), float(size["depth"]), float(size["height"])


def footprint(item: Placement) -> tuple[float, float, float, float]:
    """The axis-aligned box it covers on the floor: x_min, x_max, y_min, y_max."""
    width, depth, _ = model_size(item.model)
    c, s = abs(math.cos(item.yaw_rad)), abs(math.sin(item.yaw_rad))
    half_x = (width * c + depth * s) / 2
    half_y = (width * s + depth * c) / 2
    return item.x - half_x, item.x + half_x, item.y - half_y, item.y + half_y


def _mesh_name(mesh_path: str) -> str:
    return Path(mesh_path).stem


def mesh_assets_xml(items: tuple[Placement, ...] = FURNITURE) -> str:
    """One `<mesh>` per part of each model in use."""
    models = load_manifest()["models"]
    names = sorted({_mesh_name(p["mesh"]) for i in items for p in models[i.model]["parts"]})
    return "\n".join(f'    <mesh name="{n}" file="{n}.obj"/>' for n in names)


def _rgba(values: list[float]) -> str:
    return " ".join(f"{v:g}" for v in values)


def has_proxy(item: Placement) -> bool:
    """Does this piece get a solid ray proxy?"""
    return item.model not in OPEN_UNDERNEATH


def _proxy_xml(item: Placement) -> str:
    width, depth, height = model_size(item.model)
    top = min(height, PROXY_MAX_HEIGHT_M)
    return (
        f'      <geom name="{item.name}_proxy" type="box" pos="0 0 {top / 2}" '
        f'size="{width / 2} {depth / 2} {top / 2}" rgba="0 0 0 1" '
        f'group="{PROXY_GROUP}" contype="0" conaffinity="0"/>'
    )


def furniture_xml(items: tuple[Placement, ...] = FURNITURE) -> str:
    """A body per piece, one mesh geom per part, drawn and ray-cast but not colliding."""
    models = load_manifest()["models"]
    out = []
    for item in items:
        out.append(
            f'    <body name="{item.name}" pos="{item.x} {item.y} {item.z}" '
            f'axisangle="0 0 1 {item.yaw_rad:.6f}">'
        )
        for part in models[item.model]["parts"]:
            mesh = _mesh_name(part["mesh"])
            part_name = mesh.split("__")[1]
            out.append(
                f'      <geom name="{item.name}_{part_name}" type="mesh" mesh="{mesh}" '
                f'rgba="{_rgba(part["rgba"])}" contype="0" conaffinity="0"/>'
            )
        if has_proxy(item):
            out.append(_proxy_xml(item))
        out.append("    </body>")
    return "\n".join(out)


def is_floor_covering(item: Placement) -> bool:
    """Rugs lie flat; the robot and people can cross them."""
    return model_size(item.model)[2] <= RUG_MAX_HEIGHT_M
