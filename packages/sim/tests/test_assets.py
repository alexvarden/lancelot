"""The committed sim assets and the importer's pure parts. No GL."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
import pytest

from scripts.sim import import_assets as ia

ASSETS = Path(str(files("lancelot_sim") / "assets"))
MANIFEST = json.loads((ASSETS / "manifest.json").read_text())
MODELS: dict[str, dict[str, Any]] = MANIFEST["models"]
TEXTURES: dict[str, dict[str, str]] = MANIFEST["textures"]

TWO_MATERIALS = """\
mtllib x.mtl
v 0 0 0
v 1 0 0
v 0 1 0
v 5 5 5
v 6 5 5
v 5 6 5
v 6 6 5
usemtl red
f 1/1/1 2/2/1 3/3/1
usemtl blue
f 4//1 5//1 6//1 7//1
"""


def test_split_by_material_makes_one_part_per_material_with_rebased_indices() -> None:
    parts = {p.material: p for p in ia.split_by_material(TWO_MATERIALS)}
    assert set(parts) == {"red", "blue"}
    assert parts["red"].vertices.shape == (3, 3)
    assert parts["red"].faces.tolist() == [[0, 1, 2]]
    assert parts["blue"].vertices.shape == (4, 3)
    assert parts["blue"].faces.tolist() == [[0, 1, 2], [0, 2, 3]]
    assert parts["blue"].vertices[0].tolist() == [5, 5, 5]


def test_parse_mtl_reads_colour_and_opacity() -> None:
    text = "newmtl a\nKd 0.1 0.2 0.3\nnewmtl b\nKd 1 1 1\nd 0.5\n"
    assert ia.parse_mtl(text) == {"a": (0.1, 0.2, 0.3, 1.0), "b": (1.0, 1.0, 1.0, 0.5)}


def test_prepare_stands_upright_on_the_floor_at_the_target_size() -> None:
    # A box 2 wide (x), 4 tall (y), 1 deep (z), Y-up, off-centre.
    box = "\n".join(f"v {x} {y} {z}" for x in (10, 12) for y in (3, 7) for z in (0, 1))
    box += "\nusemtl m\nf 1 2 3\nf 4 5 6\nf 7 8 1\n"
    parts = ia.prepare(box, ia.Target("z", 1.0))
    width, depth, height = ia.size_of(parts)
    assert (width, depth, height) == pytest.approx((0.5, 0.25, 1.0))
    low = np.vstack([p.vertices for p in parts]).min(axis=0)
    assert low[2] == pytest.approx(0.0)
    assert low[0] == pytest.approx(-0.25)


def test_manifest_lists_every_mesh_file_and_nothing_missing() -> None:
    listed = {part["mesh"] for m in MODELS.values() for part in m["parts"]}
    on_disk = {f"meshes/{p.name}" for p in (ASSETS / "meshes").glob("*.obj")}
    assert listed == on_disk
    textures = {t["file"] for t in TEXTURES.values()}
    assert textures == {f"textures/{p.name}" for p in (ASSETS / "textures").glob("*.png")}


def test_every_asset_file_is_at_most_500_kb() -> None:
    sizes = {p.name: p.stat().st_size for p in ASSETS.rglob("*") if p.is_file()}
    assert sizes
    assert {n: s for n, s in sizes.items() if s > 500_000} == {}


def test_every_mesh_compiles_in_mujoco() -> None:
    meshes = sorted((ASSETS / "meshes").glob("*.obj"))
    assets = "".join(f'<mesh name="m{i}" file="{p.name}"/>' for i, p in enumerate(meshes))
    geoms = "".join(f'<geom type="mesh" mesh="m{i}"/>' for i in range(len(meshes)))
    xml = (
        f'<mujoco><compiler meshdir="{ASSETS / "meshes"}"/><asset>{assets}</asset>'
        f"<worldbody><body>{geoms}</body></worldbody></mujoco>"
    )
    model = mujoco.MjModel.from_xml_string(xml)
    assert model.nmesh == len(meshes)


def test_every_texture_loads_in_mujoco_as_2d() -> None:
    names = sorted(TEXTURES)
    assets = "".join(
        f'<texture name="{n}" type="2d" file="{Path(TEXTURES[n]["file"]).name}"/>' for n in names
    )
    xml = (
        f'<mujoco><compiler texturedir="{ASSETS / "textures"}"/><asset>{assets}</asset>'
        "<worldbody/></mujoco>"
    )
    model = mujoco.MjModel.from_xml_string(xml)
    assert model.ntex == len(names)


@pytest.mark.parametrize("name", sorted(MODELS))
def test_manifest_size_is_within_5_percent_of_target(name: str) -> None:
    model = MODELS[name]
    target = model["target"]
    size = model["size_m"]
    measured = {
        "x": size["width"],
        "y": size["depth"],
        "z": size["height"],
        "length": max(size["width"], size["depth"]),
    }[target["axis"]]
    assert measured == pytest.approx(target["metres"], rel=0.05)


def test_flat_parts_are_dropped() -> None:
    flat = ia.Part("flat", np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0.0]]), np.array([[0, 1, 2]]))
    solid = ia.Part("solid", np.array([[0, 0, 0], [1, 0, 0], [0, 1, 1.0]]), np.array([[0, 1, 2]]))
    assert [p.material for p in ia.drop_flat([flat, solid])] == ["solid"]


def _extent(name: str, material: str) -> tuple[float, float]:
    """Lowest and highest z of one part's vertices, read from its committed OBJ."""
    text = (ASSETS / "meshes" / f"{name}__{material}.obj").read_text()
    zs = [float(line.split()[3]) for line in text.splitlines() if line.startswith("v ")]
    return min(zs), max(zs)


def test_people_are_the_agreed_heights() -> None:
    assert MODELS["adult"]["size_m"]["height"] == pytest.approx(1.75, abs=0.01)
    assert MODELS["child"]["size_m"]["height"] == pytest.approx(1.0, abs=0.01)


@pytest.mark.parametrize("name", ["adult", "child"])
def test_people_stand_on_the_floor_with_hair_on_top(name: str) -> None:
    hair_low, hair_high = _extent(name, "Hair")
    shoe_low, _ = _extent(name, "Shoes")
    assert shoe_low == pytest.approx(0.0, abs=0.01)
    assert hair_high > 0.9 * MODELS[name]["size_m"]["height"]
    assert hair_low > 0.7 * hair_high  # on the head, not at the feet


def test_the_childs_head_is_bigger_for_its_height_than_the_adults() -> None:
    def head_to_height(name: str) -> float:
        low, high = _extent(name, "Hair")
        return float((high - low) / MODELS[name]["size_m"]["height"])

    assert head_to_height("child") > 1.4 * head_to_height("adult")


def test_enlarge_head_scales_only_vertices_above_the_neck_about_the_centre() -> None:
    tri = np.array([[0, 1, 2]])
    body = ia.Part("Skin", np.array([[0.0, 0, 0], [1, 1, 0], [0, 1, 1]]), tri)
    head = ia.Part("Skin", np.array([[0.0, 3, 0], [0, 5, 0], [1, 4, 1]]), tri)
    centre = np.array([0.0, 4.0, 0.0])
    low, high = ia.enlarge_head([body, head], 2.0, centre, 2.0)
    assert low.vertices.tolist() == body.vertices.tolist()
    assert high.vertices.tolist() == [[0, 2, 0], [0, 6, 0], [2, 4, 2]]


def test_shorten_legs_scales_only_vertices_below_the_hip_towards_it() -> None:
    tri = np.array([[0, 1, 2]])
    part = ia.Part("Pants", np.array([[0.0, 0, 0], [1, 2, 0], [0, 4, 1]]), tri)
    (out,) = ia.shorten_legs([part], 2.0, 0.5)
    assert out.vertices.tolist() == [[0, 1, 0], [1, 2, 0], [0, 4, 1]]
