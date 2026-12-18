# Droprcam Custom Integration

[![Tests](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/tests.yml)
[![HACS validation](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/hacs.yml/badge.svg?branch=main)](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/hacs.yml)
[![hassfest](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/hassfest.yaml/badge.svg?branch=main)](https://github.com/lispmeister/Droprcam-HACS/actions/workflows/hassfest.yaml)
[![Latest release](https://img.shields.io/github/v/release/lispmeister/Droprcam-HACS)](https://github.com/lispmeister/Droprcam-HACS/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/language-Python-3776AB?logo=python&logoColor=white)](custom_components/droprcam/)
[![Changelog](https://img.shields.io/github/v/release/lispmeister/Droprcam-HACS?label=changelog&color=orange)](CHANGELOG.md)

This custom integration provides Home Assistant support for [Droprcam](https://github.com/lispmeister/Droprcam).

The integration has a **Camera model** setting. It defaults to **Dropcam HD (default)**, which behaves like the upstream Droprcam-HACS integration and plays the camera's RTSP stream directly. Choose **Dropcam Pro v3** to use the Pro v3 playback described below. Cameras set up with an earlier release without this option have no model saved, so they use the Dropcam HD behavior until **Dropcam Pro v3** is selected under **Configure**.

The default works with Home Assistant 2024.1.0 or newer. The Dropcam Pro v3 playback uses Home Assistant's own [go2rtc](https://github.com/AlexxIT/go2rtc) server to re-encode the camera, which requires Home Assistant 2026.12.0 or newer. `default_config` starts that server on Home Assistant OS and Container. Other installs need a `go2rtc` URL in `configuration.yaml`.

The stock Pro v3 RTSP server accepts one client. Its H.264 stream drops frame boundaries, and its timestamps jump, so Home Assistant's player waits while VLC still shows a picture. On Home Assistant OS and Container, Home Assistant plays `rtsp://127.0.0.1:18554/droprcam_<id>_src`. An external go2rtc server is played from RTSP port 8554 on the same host as its API. Live view, stills, and `camera.record` all use that restream. Close other viewers when using the stock server. The newer Droprcam Pro v3 daemon supports multiple viewers. To keep all 1080 rows from a clean feed, set **Custom RTSP URL** to `rtsp://<camera_ip>/stream1` to skip re-encoding and cropping.

## Features
- **Camera:** With the default Dropcam HD model, provides the `rtsp://<camera_ip>/stream1` video stream directly, as upstream does. With **Dropcam Pro v3** selected, plays the go2rtc re-encode of `rtsp://<camera_ip>/stream1`, cropped to 1920×896.
- **Switch:** Provides a toggle for Night Vision (flips IR cut filter and turns on IR LEDs). After setup or reload, the switch shows unknown until the camera confirms a command. The camera has no state readback.
- **Light:** Controls the front status LED. With the default Dropcam HD model, blue, yellow, red and white are available, as upstream. On **Dropcam Pro v3**, an enabled light turns blue after the first snapshot on startup or reload. A manual off or color selection takes precedence until the next reload. Pro v3 accepts blue, yellow and red. Update HD automations that send white before changing models.

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=lispmeister&repository=Droprcam-HACS&category=integration)

Add this repository to your HACS custom repositories list.
Then install the "Droprcam" integration and restart Home Assistant. Your configured camera and entities carry over.

## Configuration

1. Go to **Settings** → **Devices & Services** → **Add Integration**.
2. Search for **Droprcam** and enter the camera's IP address.
3. Choose the **Camera model**: **Dropcam HD (default)** or **Dropcam Pro v3**.
4. Leave **Custom RTSP URL** blank unless you want to point the camera at another stream. With the default model, a blank field plays `rtsp://<camera_ip>/stream1` directly. With **Dropcam Pro v3**, the integration registers this go2rtc source, with the camera IP filled in:

```text
ffmpeg:rtsp://<camera_ip>/stream1#video=h264#async#raw=-vf#raw=crop=1920:896:0:0
```

For the camera at 192.168.1.58 the Pro v3 source is:

```text
ffmpeg:rtsp://192.168.1.58/stream1#video=h264#async#raw=-vf#raw=crop=1920:896:0:0
```

Treat **Custom RTSP URL** as privileged configuration. Use a trusted RTSP, RTSPS, HTTP or HTTPS stream. Pro v3 also accepts the `ffmpeg:` prefix with those URLs. Embedded credentials are stored with the configuration and passed to the configured server. Avoid putting secrets in shared diagnostics. Clear a Pro-only source before switching to HD.

A value in **Custom RTSP URL** replaces the source above. On the default model it is used as the stream URL directly. On **Dropcam Pro v3** it is sent to go2rtc unchanged. Paste the string above when you want to set the Pro v3 source explicitly. The string has no spaces. `#raw=-vf` and `#raw=crop=1920:896:0:0` are two ffmpeg arguments, `-vf` and `crop=1920:896:0:0`. Writing them as one value with a space, `#raw=-vf crop=1920:896:0:0`, makes the source fail.

`#video=h264` re-encodes on the Home Assistant host. `#async` stamps each frame with the wall clock so the player advances. The crop keeps the top 1920×896 and drops the smeared rows the Pro v3 encoder does not finish.

To change the camera address, model or source later, open the Droprcam integration and choose **Configure**. Enter an IPv4 address, a hostname or a bracketed IPv6 address. If an older entry has an `ffmpeg:` source, select Pro v3 or clear the source to use the HD default. Reload the entry if your Home Assistant version does not do so automatically.

If go2rtc restarts, Droprcam checks for a missing stream every 30 seconds and when playback starts or a snapshot fails. A recording in progress may have a gap. Changing profiles ends active recordings, cancels pending WebRTC offers and stops the old playback worker. Your saved preload preference is preserved. If the server cannot confirm producer cleanup, check Home Assistant Repairs.

Failed manual LED and night vision requests raise an error in Home Assistant so automations can detect them. The displayed state reflects the last acknowledged command. A failed hardware operation may have partially changed the camera.

## Credits

*   **[lispmeister](https://github.com/lispmeister)** — Contributed Dropcam Pro v3 support, including go2rtc integration, video stream processing, and model-specific camera controls.
