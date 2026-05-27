#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Start camera stream, UDP->HLS relay, and web server together."
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to streamer config (default: config.json)",
    )
    parser.add_argument(
        "--web-port",
        type=int,
        default=8080,
        help="Port for web server (default: 8080)",
    )
    parser.add_argument(
        "--hls-dir",
        default="web/hls",
        help="HLS output directory (default: web/hls)",
    )
    parser.add_argument(
        "--udp-input",
        default="udp://0.0.0.0:5000?overrun_nonfatal=1&fifo_size=1000000",
        help="Relay UDP input URL (default listens on port 5000)",
    )
    return parser


def popen_line_buffered(cmd: list[str], label: str) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )
    print(f"[supervisor] started {label} pid={proc.pid}")
    return proc


def stream_output(proc: subprocess.Popen[str], label: str) -> None:
    if proc.stdout is None:
        return

    line = proc.stdout.readline()
    if line:
        print(f"[{label}] {line.rstrip()}")


def terminate_process(proc: subprocess.Popen[str], label: str) -> None:
    if proc.poll() is not None:
        return

    print(f"[supervisor] stopping {label} pid={proc.pid}")
    proc.terminate()


def kill_if_running(proc: subprocess.Popen[str], label: str) -> None:
    if proc.poll() is None:
        print(f"[supervisor] killing {label} pid={proc.pid}")
        proc.kill()


def main() -> int:
    args = build_parser().parse_args()
    root = Path(__file__).resolve().parent
    config_path = (root / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config)

    if not config_path.exists():
        print(f"[supervisor] config not found: {config_path}", file=sys.stderr)
        return 1

    if shutil.which("ffmpeg") is None:
        print("[supervisor] ffmpeg not found. Install ffmpeg first.", file=sys.stderr)
        return 1

    streamer_cmd = [
        sys.executable,
        str(root / "streamer.py"),
        "--config",
        str(config_path),
    ]
    relay_cmd = [
        sys.executable,
        str(root / "relay_udp_to_hls.py"),
        "--udp-input",
        args.udp_input,
        "--output-dir",
        str((root / args.hls_dir).resolve()),
    ]
    web_cmd = [
        sys.executable,
        str(root / "serve_web.py"),
        "--port",
        str(args.web_port),
        "--root",
        str((root / "web").resolve()),
    ]

    processes: list[tuple[str, subprocess.Popen[str]]] = []
    stopping = False

    def handle_stop(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    try:
        processes.append(("streamer", popen_line_buffered(streamer_cmd, "streamer")))
        time.sleep(0.2)
        processes.append(("relay", popen_line_buffered(relay_cmd, "relay")))
        time.sleep(0.2)
        processes.append(("web", popen_line_buffered(web_cmd, "web")))

        print(
            f"[supervisor] web viewer: http://localhost:{args.web_port} "
            "(or http://<pi-ip>:{args.web_port})"
        )

        while not stopping:
            for label, proc in processes:
                stream_output(proc, label)
                code = proc.poll()
                if code is not None:
                    print(f"[supervisor] {label} exited with code {code}")
                    stopping = True
                    break
            time.sleep(0.05)

    finally:
        for label, proc in processes:
            terminate_process(proc, label)

        end_by = time.time() + 4.0
        for _label, proc in processes:
            if proc.poll() is None:
                remaining = max(0.0, end_by - time.time())
                try:
                    proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    pass

        for label, proc in processes:
            kill_if_running(proc, label)

    print("[supervisor] all processes stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
