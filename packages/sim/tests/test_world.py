"""The world's lighting, pinned in the XML (no GL needed)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from lancelot_sim.world import SCENARIOS, build_world_xml

ROOM_CENTRES_X = (0.0, 3.0)


def test_lighting_is_a_homes_not_a_headlight_wash() -> None:
    root = ET.fromstring(build_world_xml(SCENARIOS["empty"]))
    headlight = root.find("visual/headlight")
    assert headlight is not None
    assert max(float(v) for v in headlight.attrib["diffuse"].split()) <= 0.2

    lights = root.findall(".//light")
    for centre_x in ROOM_CENTRES_X:
        in_room = [
            light
            for light in lights
            if light.attrib.get("directional") == "false"
            and light.attrib.get("castshadow") == "true"
            and float(light.attrib["pos"].split()[0]) == centre_x
        ]
        assert in_room, f"no shadow-casting ceiling light over x={centre_x}"
