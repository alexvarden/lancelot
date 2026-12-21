from __future__ import annotations

import pytest
from lancelot_protocol.config import JointName, RobotConfig, ServoBoardConfig, ServoJoint
from lancelot_protocol.inventory import inventory_from_config
from lancelot_protocol.messages import client_message_adapter
from pydantic import ValidationError


def _joint(name: str, channel: int) -> ServoJoint:
    return ServoJoint(name=JointName(name), channel=channel, min_deg=30, max_deg=150, centre_deg=90)


def test_empty_config_means_nothing_fitted() -> None:
    inventory = inventory_from_config(RobotConfig())
    assert inventory.drive is None
    assert inventory.joints == ()
    assert inventory.video is None


def test_duplicate_servo_channel_is_rejected() -> None:
    with pytest.raises(ValidationError, match="channels must be unique"):
        ServoBoardConfig(joints=(_joint("a", 11), _joint("b", 11)))


def test_centre_outside_limits_is_rejected() -> None:
    with pytest.raises(ValidationError, match="min_deg <= centre_deg <= max_deg"):
        ServoJoint(name=JointName("a"), channel=1, min_deg=60, max_deg=120, centre_deg=30)


def test_unknown_config_keys_are_rejected() -> None:
    with pytest.raises(ValidationError):
        RobotConfig.model_validate({"drvie": {}})


def test_drive_speed_out_of_range_is_rejected() -> None:
    with pytest.raises(ValidationError):
        client_message_adapter.validate_json('{"type": "drive", "left": 1.5, "right": 0}')
