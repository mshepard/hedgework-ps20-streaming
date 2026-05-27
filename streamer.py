#!/usr/bin/env python3
"""
H.264 video streamer for Raspberry Pi 4 + Camera Module 3.

Design goals:
- Keep power consumption and bandwidth low by default
- Use hardware H.264 encoder through picamera2
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from pathlib import Path
from typing import Any

from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import FfmpegOutput

PROFILE_DEFAULTS: dict[str, dict[str, int]] = {
    "low_power": {"fps": 10, "bitrate": 800_000, "intra_period": 20},
    "balanced": {"fps": 12, "bitrate": 1_000_000, "intra_period": 24},
    "high_quality": {"fps": 15, "bitrate": 1_500_000, "intra_period": 30},
}


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(
            f"Config file not found: {path}. Copy config.example.json to config.json first."
        )

    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def merged_settings(config: dict[str, Any]) -> dict[str, Any]:
    profile_name = config.get("profile", "low_power")
    if profile_name not in PROFILE_DEFAULTS:
        raise ValueError(
            f"Unknown profile '{profile_name}'. "
            f"Expected one of: {', '.join(PROFILE_DEFAULTS)}"
        )

    defaults = PROFILE_DEFAULTS[profile_name]
    camera_cfg = config.get("camera", {})
    encoder_cfg = config.get("encoder", {})
    stream_cfg = config.get("stream", {})

    width = int(camera_cfg.get("width", 1280))
    height = int(camera_cfg.get("height", 720))

    return {
        "profile": profile_name,
        "destination": str(stream_cfg.get("destination", "udp://127.0.0.1:5000")),
        "width": width,
        "height": height,
        "fps": int(camera_cfg.get("fps", defaults["fps"])),
        "bitrate": int(encoder_cfg.get("bitrate", defaults["bitrate"])),
        "intra_period": int(encoder_cfg.get("intra_period", defaults["intra_period"])),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Stream H.264 from Pi Camera 3 using config-defined resolution."
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to JSON config file (default: config.json)",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    config = load_config(Path(args.config))
    settings = merged_settings(config)

    print(
        "Starting stream with profile={profile} destination={destination} "
        "size={width}x{height} fps={fps} bitrate={bitrate}".format(**settings)
    )

    picam2 = Picamera2()
    video_config = picam2.create_video_configuration(
        main={"size": (settings["width"], settings["height"]), "format": "YUV420"},
        controls={"FrameRate": float(settings["fps"])},
    )
    picam2.configure(video_config)

    encoder = H264Encoder(
        bitrate=settings["bitrate"],
        iperiod=settings["intra_period"],
    )
    output = FfmpegOutput(settings["destination"])

    stop_requested = False

    def _signal_handler(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    picam2.start()
    picam2.start_recording(encoder, output)

    try:
        while not stop_requested:
            time.sleep(0.5)
    finally:
        picam2.stop_recording()
        picam2.stop()
        print("Stream stopped.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
