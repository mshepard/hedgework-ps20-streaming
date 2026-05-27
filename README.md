# BasicStream

Low-power H.264 streaming starter for Raspberry Pi 4 + Camera Module 3 using `picamera2`.

## What this does

- Streams H.264 using the hardware encoder (`H264Encoder`)
- Uses config-defined frame size
- Uses low-power defaults suitable for solar installations
- Sends stream to an `ffmpeg`-compatible destination (default `udp://127.0.0.1:5000`)
- Includes a browser viewer by relaying UDP stream to HLS

## Quick start

1. Install dependencies:

   ```bash
   python3 -m pip install -r requirements.txt
   ```

2. Create your config:

   ```bash
   cp config.example.json config.json
   ```

3. Run:

   ```bash
   python3 streamer.py --config config.json
   ```

## Config

Example:

```json
{
  "profile": "low_power",
  "stream": {
    "destination": "udp://127.0.0.1:5000"
  },
  "camera": {
    "width": 1280,
    "height": 720,
    "fps": 12
  },
  "encoder": {
    "bitrate": 1000000,
    "intra_period": 24
  }
}
```

### Profiles

- `low_power`: 10 fps, 800 kbps
- `balanced`: 12 fps, 1000 kbps
- `high_quality`: 15 fps, 1500 kbps

Any explicit values in `camera` or `encoder` override profile defaults.

## Resolution behavior

- The app uses the width and height provided in `camera`.
- The default example uses `1280x720`, but larger or smaller sizes are allowed.

## Network receive test (on another host)

For a quick UDP receive test:

```bash
ffplay -fflags nobuffer -flags low_delay -framedrop -strict experimental udp://0.0.0.0:5000
```

You may need to adjust firewall/network routing for your deployment.

## Web client (view in browser)

Browsers cannot play raw UDP directly. This project includes a relay path:

1. `streamer.py` sends UDP video.
2. `relay_udp_to_hls.py` converts UDP to HLS files (`web/hls/stream.m3u8`).
3. `serve_web.py` hosts the web client at `web/index.html`.

### Start sequence (3 terminals)

Terminal 1 (camera stream):

```bash
python3 streamer.py --config config.json
```

Terminal 2 (UDP -> HLS relay):

```bash
python3 relay_udp_to_hls.py
```

Terminal 3 (web server):

```bash
python3 serve_web.py --port 8080
```

Open:

- [http://localhost:8080](http://localhost:8080)

If viewing from another device on your LAN, use:

- `http://<pi-ip>:8080`

## One-command supervisor

Use `start_stream.py` to launch all three components together (streamer, relay, web server):

```bash
python3 start_stream.py --config config.json --web-port 8080
```

Stop everything with `Ctrl+C`.

## Run at boot with systemd

This project includes:

- `deploy/basicstream.service` (service template)
- `deploy/install_systemd.sh` (installer for Raspberry Pi)

### Install

On the Raspberry Pi, from the project directory:

```bash
sudo bash deploy/install_systemd.sh
```

### Common operations

```bash
sudo systemctl status basicstream.service
sudo systemctl restart basicstream.service
sudo systemctl stop basicstream.service
sudo journalctl -u basicstream.service -f
```

### Optional install variables

You can override defaults if needed:

```bash
sudo APP_USER=pi APP_DIR=/opt/basicstream bash deploy/install_systemd.sh
```
# hedgework-ps20-streaming
