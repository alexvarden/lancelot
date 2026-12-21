from __future__ import annotations

import shlex

from lancelot_protocol.config import CameraConfig
from lancelot_robot.video import ffmpeg_command, mediamtx_config


def test_ffmpeg_reads_mjpeg_and_publishes_to_the_cam_path() -> None:
    command = ffmpeg_command(CameraConfig(device="/dev/video2", width=640, height=480, fps=25))
    joined = " ".join(command)
    assert "-input_format mjpeg -video_size 640x480 -framerate 25 -i /dev/video2" in joined
    assert "-c:v h264_v4l2m2m" in joined
    assert "-g 25 -bf 0" in joined
    assert command[-1] == "rtsp://127.0.0.1:8554/cam"


def test_software_fallback_uses_libx264_low_latency() -> None:
    joined = " ".join(ffmpeg_command(CameraConfig(encoder="libx264")))
    assert "-c:v libx264 -preset ultrafast -tune zerolatency" in joined


def test_config_runs_ffmpeg_on_the_path_and_restarts_it() -> None:
    camera = CameraConfig()
    text = mediamtx_config(camera)
    assert "  cam:\n" in text
    assert f"    runOnInit: {shlex.join(ffmpeg_command(camera))}\n" in text
    assert "runOnInitRestart: yes" in text
    assert "webrtcAddress: :8889" in text
