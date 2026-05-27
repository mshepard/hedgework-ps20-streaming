#!/usr/bin/env python3
"""
Relay a UDP video stream to browser-friendly HLS segments using ffmpeg.

Expected input: MPEG-TS over UDP containing H.264 video.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Relay UDP stream to HLS files.")
    parser.add_argument(
        "--udp-input",
        default="udp://0.0.0.0:5000?overrun_nonfatal=1&fifo_size=1000000",
        help="UDP input URL to ingest from (default: port 5000)",
    )
    parser.add_argument(
        "--output-dir",
        default="web/hls",
        help="Directory where HLS files are written (default: web/hls)",
    )
    parser.add_argument(
        "--segment-time",
        type=int,
        default=1,
        help="HLS segment duration seconds (default: 1)",
    )
    parser.add_argument(
        "--list-size",
        type=int,
        default=6,
        help="HLS playlist size (default: 6)",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    if shutil.which("ffmpeg") is None:
        print("ffmpeg not found. Install ffmpeg first.", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    playlist = output_dir / "stream.m3u8"

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "warning",
        "-fflags",
        "nobuffer",
        "-flags",
        "low_delay",
        "-i",
        args.udp_input,
        "-c:v",
        "copy",
        "-an",
        "-f",
        "hls",
        "-hls_time",
        str(args.segment_time),
        "-hls_list_size",
        str(args.list_size),
        "-hls_flags",
        "delete_segments+append_list+omit_endlist",
        str(playlist),
    ]

    print("Starting relay:")
    print(" ".join(cmd))

    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"Relay exited with error code {exc.returncode}", file=sys.stderr)
        return exc.returncode
    except KeyboardInterrupt:
        print("Relay stopped.")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
