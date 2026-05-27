# BasicStream Testing Guide

Validate the baseline stack before adding motion-triggered streaming or other optimizations.

## 1) Functional test (end-to-end)

On the Pi, from the project directory:

```bash
sudo apt update
sudo apt install -y ffmpeg python3-pip
python3 -m pip install -r requirements.txt
cp config.example.json config.json
python3 start_stream.py --config config.json --web-port 8080
```

You should see supervisor logs for all three processes: `streamer`, `relay`, and `web`.

### Check each layer

| Layer | What to verify |
|-------|----------------|
| Camera/encoder | `[streamer] Starting stream with profile=... size=1280x720...` |
| UDP relay | `web/hls/stream.m3u8` appears and updates |
| Web viewer | Open `http://<pi-ip>:8080` — video plays |

### Quick CLI checks on the Pi

```bash
# HLS playlist is being written
ls -lt web/hls/

# UDP is arriving (optional)
sudo tcpdump -i any udp port 5000 -c 20
```

### If video does not play

- Confirm camera is enabled: `libcamera-hello --list-cameras`
- Check logs for errors: look at `[streamer]` and `[relay]` output
- Try direct UDP test on another machine: `ffplay udp://<pi-ip>:5000`

## 2) Bandwidth measurement

Your config targets ~1 Mbps video (`bitrate: 1000000`), but actual usage depends on scene complexity (motion, night noise, etc.).

### A. Measure UDP output (streamer only)

While `streamer.py` is running:

```bash
sudo iftop -i wlan0 -f "udp port 5000"
```

Or capture and analyze:

```bash
sudo tcpdump -i any udp port 5000 -w /tmp/stream.pcap
# let it run 60 seconds, then Ctrl+C
sudo tcpdump -r /tmp/stream.pcap | wc -l   # packet count
# better: open in Wireshark on your laptop for bitrate graph
```

### B. Measure HLS delivery (web viewer open)

While a browser is playing at `http://<pi-ip>:8080`:

```bash
sudo iftop -i wlan0 -f "port 8080"
```

HLS bandwidth is usually close to the encoded stream rate plus a small overhead for segment requests.

### C. Rough expected numbers (720p, low_power profile)

| Component | Approx bandwidth |
|-----------|------------------|
| UDP stream (configured) | ~0.8–1.0 Mbps |
| With relay + 1 viewer | ~1.0–1.2 Mbps total outbound |
| Idle (no viewer, stream running) | ~0.8–1.0 Mbps (UDP loopback only) |

Note: with no browser connected, the relay still consumes the UDP stream locally — bandwidth is mostly on `lo`, not Wi-Fi.

## 3) Power measurement

Use a USB power meter inline with the Pi's power supply, or a bench supply with current readout.

### Baseline comparison

Run each state for 5–10 minutes and note average watts.

| Test state | What's running |
|------------|----------------|
| **Idle Pi** | Booted, no camera, no stream |
| **Camera idle** | Camera on, no encoding (harder to isolate — skip if awkward) |
| **Stream only** | `python3 streamer.py --config config.json` |
| **Full stack** | `python3 start_stream.py --config config.json` |
| **Full stack + viewer** | Above + browser playing |

### On-Pi CPU proxy (no hardware meter)

Useful for relative comparisons, not absolute watts:

```bash
# While streaming
top -b -n 5 -d 2 | grep -E "python|ffmpeg|CPU"

# Temperature (thermal throttling affects power/performance)
vcgencmd measure_temp
vcgencmd get_throttled
```

### What to expect (Pi 4 + Camera Module 3, ballpark)

These are rough guides — your solar setup and scene will differ:

| State | Typical draw (approx) |
|-------|------------------------|
| Pi 4 idle | ~2–3 W |
| Pi 4 + 720p H.264 stream | ~4–6 W |
| Pi 4 + stream + ffmpeg relay | ~5–7 W |
| Night / noisy scene | Can jump higher (bitrate spikes) |

## 4) Suggested test matrix

Run these in order and record results in a simple table:

1. **Config:** `low_power` profile, 1280×720, 12 fps, 1 Mbps
2. **Duration:** 10 minutes per test
3. **Record:** avg W (meter), avg Mbps (iftop), CPU %, temp, any dropped frames/errors

Then repeat with:

- `balanced` profile
- Lower resolution (e.g. 960×540) if power/bandwidth is too high

## 5) Things worth watching during tests

- **Night vs day** — night often uses more bandwidth (sensor noise)
- **Wind/motion in frame** — more motion → higher actual bitrate than configured cap allows momentarily
- **Wi-Fi vs Ethernet** — Ethernet is lower power and more stable for streaming
- **Thermal throttling** — `vcgencmd get_throttled` should return `0x0` if healthy

## 6) Log template

```
Date:
Config profile:
Resolution / fps / bitrate:
Test duration:

Idle Pi:           ___ W
Streamer only:     ___ W, ___ Mbps UDP
Full stack:        ___ W
Full stack + view: ___ W, ___ Mbps to client
CPU avg:           ___ %
Temp max:          ___ °C
Notes (day/night, scene):
```
