"""Import the CC0 sim assets (plan 0016, ADR 0015) from the downloads into the package.

MuJoCo ignores MTL files and gives a mesh one colour, so each Kenney OBJ is split into one OBJ
per material, scaled to a real-world size, stood upright (Y-up to Z-up) and set on z = 0. The
colours go in `manifest.json`. Textures are resized to PNG.

    uv run python -I scripts/sim/import_assets.py <downloads-root>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

ASSETS_DIR = Path(__file__).resolve().parents[2] / "packages/sim/src/lancelot_sim/assets"
MAX_FILE_BYTES = 500_000
TEXTURE_SIZES_PX = (512, 384, 256)
MIN_THICKNESS_M = 0.001
DOG_RGBA = (0.45, 0.32, 0.2, 1.0)

KENNEY_DIR = "1-kenney-furniture/Models/OBJ format"
DOG_FILE = "3-quaternius-animated-animales/Animal Pack Vol.2 by @Quaternius/OBJ/Dog.obj"
PEOPLE_DIR = "2-quaternius-posed-humans"
# Zip hashes as given with the downloads (the zips themselves are not kept next to the files).
PEOPLE_ZIPS = (
    ("Female", "b72d94f87dfc737f6b8320dc87b9ab97f5d90d055879d00bc03aedae880caa61"),
    ("Male", "12ef5aa3089ac3576add2bb4798b3958be57b3a923de1d0cb414b06f20205fab"),
)
# The head starts above this fraction of the body's height, measured from the lowest vertex. In
# both bodies the neck is bare skin with no vertices between 75 and 80 percent of the height.
NECK_FRACTION = 0.78
CHILD_HEAD_SCALE = 1.5
# Legs start at this fraction of the body's height; a child's are shorter against the torso.
HIP_FRACTION = 0.5
CHILD_LEG_SCALE = 0.9

Array = NDArray[np.float64]


@dataclass(frozen=True)
class Target:
    """One real-world dimension a model is scaled to: x (width), y (depth), z (height) or length."""

    axis: str
    metres: float


# Real-world sizes in metres. "length" is the longer of x and y once the model is upright.
TARGETS: Mapping[str, Target] = {
    "loungeSofa": Target("x", 2.0),
    "tableCoffee": Target("length", 1.1),
    "rugRectangle": Target("x", 2.0),
    "bookcaseOpen": Target("z", 1.8),
    "televisionModern": Target("x", 1.1),
    "cabinetTelevision": Target("x", 1.4),
    "table": Target("length", 1.5),
    "chairCushion": Target("z", 0.9),
    "kitchenCabinet": Target("z", 0.9),
    "kitchenCabinetUpper": Target("z", 0.7),
    "kitchenFridge": Target("z", 1.8),
    "kitchenStove": Target("z", 0.9),
    "kitchenSink": Target("z", 0.9),
    "lampRoundFloor": Target("z", 1.6),
    "pottedPlant": Target("z", 0.9),
    "dog": Target("length", 0.75),
    "adult": Target("z", 1.75),
    "child": Target("z", 1.0),
}


@dataclass(frozen=True)
class PersonSource:
    """Which Quaternius files make a person, and how much to enlarge the head (1 = not at all)."""

    body: str
    hair: str
    head_scale: float = 1.0
    leg_scale: float = 1.0


PEOPLE: Mapping[str, PersonSource] = {
    "adult": PersonSource("Male_Standing", "Male_Hairstyle_1"),
    "child": PersonSource(
        "Female_Standing", "Female_Hairstyle_1", CHILD_HEAD_SCALE, CHILD_LEG_SCALE
    ),
}

TEXTURES: Mapping[str, tuple[str, str, str]] = {
    # name: (folder, file, ambientCG id)
    "wood_floor": ("4-ambientcg-woodfloor064", "WoodFloor064_1K-JPG_Color.jpg", "WoodFloor064"),
    "carpet": ("5-ambientcg-carpet001", "Carpet001_1K-JPG_Color.jpg", "Carpet001"),
    "painted_plaster": (
        "6-ambientcg-paintedplaster017",
        "PaintedPlaster017_1K-JPG_Color.jpg",
        "PaintedPlaster017",
    ),
    "kitchen_tiles": ("7-ambientcg-tiles107", "Tiles107_1K-JPG_Color.jpg", "Tiles107"),
}


@dataclass(frozen=True)
class Part:
    """One material's triangles, with vertices numbered from zero."""

    material: str
    vertices: Array
    faces: NDArray[np.int64]


def parse_mtl(text: str) -> dict[str, tuple[float, float, float, float]]:
    """Return each material's diffuse colour (`Kd`) with its opacity (`d`) as RGBA."""
    colours: dict[str, list[float]] = {}
    current = ""
    for line in text.splitlines():
        words = line.split()
        if len(words) >= 2 and words[0] == "newmtl":
            current = words[1]
            colours[current] = [0.8, 0.8, 0.8, 1.0]
        elif len(words) >= 4 and words[0] == "Kd" and current:
            colours[current][:3] = [float(w) for w in words[1:4]]
        elif len(words) >= 2 and words[0] == "d" and current:
            colours[current][3] = float(words[1])
    return {name: (c[0], c[1], c[2], c[3]) for name, c in colours.items()}


def _vertex_index(word: str, count: int) -> int:
    """The zero-based vertex index in a face word like `3/1/2`; negative counts from the end."""
    raw = int(word.split("/", maxsplit=1)[0])
    return raw - 1 if raw > 0 else count + raw


def parse_obj(text: str) -> tuple[Array, dict[str, list[tuple[int, int, int]]]]:
    """Read vertices and triangles per material; polygons are fanned into triangles."""
    vertices: list[list[float]] = []
    groups: dict[str, list[tuple[int, int, int]]] = {}
    material = "default"
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "v" and len(words) >= 4:
            vertices.append([float(w) for w in words[1:4]])
        elif words[0] == "usemtl" and len(words) >= 2:
            material = words[1]
        elif words[0] == "f" and len(words) >= 4:
            ids = [_vertex_index(w, len(vertices)) for w in words[1:]]
            tris = groups.setdefault(material, [])
            tris.extend((ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1))
    return np.array(vertices, dtype=np.float64), groups


def split_by_material(text: str) -> list[Part]:
    """Split an OBJ into one part per `usemtl` group, with only its vertices, re-indexed."""
    vertices, groups = parse_obj(text)
    parts = []
    for material, tris in groups.items():
        faces = np.array(tris, dtype=np.int64)
        used, inverse = np.unique(faces, return_inverse=True)
        parts.append(Part(material, vertices[used], inverse.reshape(-1, 3).astype(np.int64)))
    return parts


def y_up_to_z_up(vertices: Array) -> Array:
    """Rotate 90 degrees about x: (x, y, z) becomes (x, -z, y), so the height axis is z."""
    return np.column_stack([vertices[:, 0], -vertices[:, 2], vertices[:, 1]])


def size_of(parts: Sequence[Part]) -> tuple[float, float, float]:
    """Width, depth and height of all parts together."""
    lo, hi = _bounds(parts)
    return float(hi[0] - lo[0]), float(hi[1] - lo[1]), float(hi[2] - lo[2])


def _bounds(parts: Sequence[Part]) -> tuple[Array, Array]:
    stacked = np.vstack([p.vertices for p in parts])
    return stacked.min(axis=0), stacked.max(axis=0)


def scale_factor(size: tuple[float, float, float], target: Target) -> float:
    """What to multiply a model of this size by to make its target dimension right."""
    width, depth, height = size
    measured = {"x": width, "y": depth, "z": height, "length": max(width, depth)}[target.axis]
    return target.metres / measured


def place(parts: Sequence[Part], scale: float) -> list[Part]:
    """Scale, then centre in x and y and set the base on z = 0."""
    lo, hi = _bounds(parts)
    shift = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    return [Part(p.material, (p.vertices - shift) * scale, p.faces) for p in parts]


def upright(parts: Sequence[Part]) -> list[Part]:
    """Rotate every part from Y-up to Z-up."""
    return [Part(p.material, y_up_to_z_up(p.vertices), p.faces) for p in parts]


def drop_flat(parts: Sequence[Part]) -> list[Part]:
    """Drop parts with no thickness: MuJoCo cannot build a convex hull of a flat mesh."""
    return [p for p in parts if float(np.ptp(p.vertices, axis=0).min()) >= MIN_THICKNESS_M]


def neck_height(parts: Sequence[Part]) -> float:
    """Where the head starts: `NECK_FRACTION` of the way up the body, in the parts' own frame."""
    lo, hi = _bounds(parts)
    return float(lo[1] + NECK_FRACTION * (hi[1] - lo[1]))


def head_centre(parts: Sequence[Part], neck_y: float) -> Array:
    """The middle of the box around the skin above the neck (Y-up frame)."""
    skin = np.vstack([p.vertices for p in parts if p.material == "Skin"])
    head = skin[skin[:, 1] > neck_y]
    return (head.min(axis=0) + head.max(axis=0)) / 2


def move_to(parts: Sequence[Part], centre: Array) -> list[Part]:
    """Translate parts so the middle of their bounding box is at `centre`."""
    lo, hi = _bounds(parts)
    shift = centre - (lo + hi) / 2
    return [Part(p.material, p.vertices + shift, p.faces) for p in parts]


def enlarge_head(parts: Sequence[Part], neck_y: float, centre: Array, factor: float) -> list[Part]:
    """Scale every vertex above `neck_y` about `centre` by `factor` (Y-up frame)."""
    out = []
    for p in parts:
        v = p.vertices.copy()
        above = v[:, 1] > neck_y
        v[above] = centre + (v[above] - centre) * factor
        out.append(Part(p.material, v, p.faces))
    return out


def shorten_legs(parts: Sequence[Part], hip_y: float, factor: float) -> list[Part]:
    """Scale the height of every vertex below `hip_y` towards `hip_y` by `factor` (Y-up frame)."""
    out = []
    for p in parts:
        v = p.vertices.copy()
        below = v[:, 1] < hip_y
        v[below, 1] = hip_y + (v[below, 1] - hip_y) * factor
        out.append(Part(p.material, v, p.faces))
    return out


def dress_person(
    body: Sequence[Part], hair: Sequence[Part], head_scale: float, leg_scale: float = 1.0
) -> list[Part]:
    """The body with its hair on the head, the head enlarged by `head_scale`, in the Y-up frame.

    The hair file is centred on the origin, so it is moved to the middle of the head first.
    """
    neck_y = neck_height(body)
    centre = head_centre(body, neck_y)
    parts = [*body, *move_to(hair, centre)]
    lo, hi = _bounds(body)
    hip_y = float(lo[1] + HIP_FRACTION * (hi[1] - lo[1]))
    return shorten_legs(enlarge_head(parts, neck_y, centre, head_scale), hip_y, leg_scale)


def prepare_person(source: PersonSource, target: Target, root: Path) -> list[Part]:
    """Split, add hair, enlarge the head, stand upright and scale so the total height is right."""
    folder = root / PEOPLE_DIR
    body = split_by_material((folder / f"{source.body}.obj").read_text())
    hair = split_by_material((folder / f"{source.hair}.obj").read_text())
    parts = upright(dress_person(body, hair, source.head_scale, source.leg_scale))
    return drop_flat(place(parts, scale_factor(size_of(parts), target)))


def person_colours(
    source: PersonSource, root: Path
) -> dict[str, tuple[float, float, float, float]]:
    """Body and hair material colours from their MTL files."""
    folder = root / PEOPLE_DIR
    colours = parse_mtl((folder / f"{source.body}.mtl").read_text())
    colours.update(parse_mtl((folder / f"{source.hair}.mtl").read_text()))
    return colours


def format_obj(part: Part) -> str:
    """The part as OBJ text with vertices and faces only."""
    lines = [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in part.vertices]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in part.faces]
    return "\n".join(lines) + "\n"


def prepare(text: str, target: Target) -> list[Part]:
    """Split, stand upright, scale to the target and set on the floor."""
    parts = upright(split_by_material(text))
    return drop_flat(place(parts, scale_factor(size_of(parts), target)))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_model(
    name: str,
    parts: Sequence[Part],
    colours: Mapping[str, tuple[float, float, float, float]],
    source: str,
    out_dir: Path,
) -> dict[str, object]:
    width, depth, height = size_of(parts)
    entries = []
    for part in parts:
        file = f"{name}__{part.material}.obj"
        (out_dir / "meshes" / file).write_text(format_obj(part))
        rgba = [round(c, 4) for c in colours[part.material]]
        entries.append({"mesh": f"meshes/{file}", "rgba": rgba})
    target = TARGETS[name]
    return {
        "source": source,
        "target": {"axis": target.axis, "metres": target.metres},
        "size_m": {"width": round(width, 4), "depth": round(depth, 4), "height": round(height, 4)},
        "parts": entries,
    }


def import_models(root: Path, out_dir: Path) -> dict[str, object]:
    """Import every model in `TARGETS`; returns the manifest's `models` section."""
    models: dict[str, object] = {}
    for name in TARGETS:
        if name in PEOPLE:
            person = PEOPLE[name]
            parts = prepare_person(person, TARGETS[name], root)
            credit = f"Quaternius Background Posed Humans: {person.body} + {person.hair}"
            models[name] = _write_model(name, parts, person_colours(person, root), credit, out_dir)
            continue
        if name == "dog":
            text = (root / DOG_FILE).read_text()
            colours = {"Dog": DOG_RGBA}
            source = "Quaternius Animal Pack Vol.2: Dog.obj"
        else:
            text = (root / KENNEY_DIR / f"{name}.obj").read_text()
            colours = parse_mtl((root / KENNEY_DIR / f"{name}.mtl").read_text())
            source = f"Kenney Furniture Kit 2.0: {name}.obj"
        parts = prepare(text, TARGETS[name])
        models[name] = _write_model(name, parts, colours, source, out_dir)
    return models


def encode_texture(image: NDArray[Any]) -> tuple[bytes, int]:
    """PNG bytes at the largest size in `TEXTURE_SIZES_PX` that fits the file limit."""
    height, width = image.shape[:2]
    data = b""
    for size in TEXTURE_SIZES_PX:
        factor = size / max(height, width)
        small = cv2.resize(
            image, (round(width * factor), round(height * factor)), interpolation=cv2.INTER_AREA
        )
        _, buffer = cv2.imencode(".png", small, [cv2.IMWRITE_PNG_COMPRESSION, 9])
        data = bytes(buffer)
        if len(data) <= MAX_FILE_BYTES:
            return data, size
    return data, TEXTURE_SIZES_PX[-1]


def import_textures(root: Path, out_dir: Path) -> dict[str, object]:
    """Convert each colour map to PNG; returns the manifest's `textures` section."""
    textures: dict[str, object] = {}
    for name, (folder, file, ambient_id) in TEXTURES.items():
        image = cv2.imread(str(root / folder / file))
        if image is None:
            raise FileNotFoundError(root / folder / file)
        data, size = encode_texture(image)
        (out_dir / "textures" / f"{name}.png").write_bytes(data)
        textures[name] = {
            "file": f"textures/{name}.png",
            "source": f"ambientCG {ambient_id} (Color map)",
            "size_px": size,
        }
    return textures


def _archive(root: Path, folder: str) -> tuple[str, str]:
    zips = sorted((root / folder).glob("*.zip"))
    return zips[0].name, _sha256(zips[0])


def licences_text(root: Path) -> str:
    """The text of `LICENCES.md`: each source, its licence, its archive hash, what was done."""
    cc0 = "CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/)"
    kenney = _archive(root, "1-kenney-furniture")
    quat = _archive(root, "3-quaternius-animated-animales")
    sources = [
        ("Kenney Furniture Kit 2.0", "https://kenney.nl/assets/furniture-kit", cc0, kenney),
        (
            "Quaternius Animal Pack Vol.2 (Dog)",
            "https://opengameart.org/content/animated-animales-low-poly",
            cc0,
            quat,
        ),
    ]
    for name, (folder, _file, ambient_id) in TEXTURES.items():
        sources.append(
            (
                f"ambientCG {ambient_id} ({name}.png)",
                f"https://ambientcg.com/view?id={ambient_id}",
                "CC0 (https://docs.ambientcg.com/license/)",
                _archive(root, folder),
            )
        )
    lines = [
        "# Asset licences",
        "",
        "All assets here are CC0. Generated by `scripts/sim/import_assets.py`.",
        "",
    ]
    for title, page, licence, (archive, digest) in sources:
        lines += [
            f"## {title}",
            "",
            f"- Page: {page}",
            f"- Licence: {licence}",
            f"- Archive: `{archive}`, sha256 `{digest}`",
            "",
        ]
    lines += [
        "## Quaternius Background Posed Humans (adult, child)",
        "",
        "- Page: https://quaternius.com/packs/backgroundposedhumans.html",
        f"- Licence: {cc0}",
    ]
    lines += [f"- {gender} pack zip: sha256 `{digest}`" for gender, digest in PEOPLE_ZIPS]
    lines.append("")
    lines += [
        "## What was done",
        "",
        "- Models (`meshes/`): each OBJ split into one file per material (MuJoCo gives a mesh one",
        "  colour; the colours are in `manifest.json`), normals and UVs dropped, rotated from Y-up",
        "  to Z-up, scaled to a real-world size (table in the importer), centred in x",
        "  and y with the base on z = 0.",
        "  The dog's grey was replaced with brown. Parts with no thickness were dropped.",
        "- People (`adult`, `child`): Male_Standing and Female_Standing, each with its hairstyle",
        "  OBJ moved onto the head. The child's head (everything above 78% of the body height) is",
        "  scaled 1.5 times about its centre and the legs (below half the height) shortened to 0.9",
        "  then the whole is scaled to 1.0 m; the adult is 1.75 m. Colours are the MTL diffuse",
        "  colours.",
        "- Textures (`textures/`): the colour map only, converted from JPEG to PNG, at most",
        "  512 px on the longest side (smaller if the PNG would exceed 500 KB).",
        "",
    ]
    return "\n".join(lines)


def run(root: Path, out_dir: Path) -> None:
    """Rebuild `out_dir` from the downloads in `root`."""
    for sub in ("meshes", "textures"):
        shutil.rmtree(out_dir / sub, ignore_errors=True)
        (out_dir / sub).mkdir(parents=True)
    manifest = {"models": import_models(root, out_dir), "textures": import_textures(root, out_dir)}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    (out_dir / "LICENCES.md").write_text(licences_text(root))


def main() -> None:
    """Command line: `import_assets.py <downloads-root> [--out DIR]`."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="folder holding the unzipped downloads")
    parser.add_argument("--out", type=Path, default=ASSETS_DIR)
    args = parser.parse_args()
    run(args.root, args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
