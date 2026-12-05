# Droprcam Custom Integration

This custom integration provides Home Assistant support for [Droprcam](https://github.com/weegeeday/Droprcam).

It requires Home Assistant 2026.12.0 or newer. Home Assistant's own [go2rtc](https://github.com/AlexxIT/go2rtc) server re-encodes the camera. `default_config` starts that server on Home Assistant OS and Container. Other installs need a `go2rtc` URL in `configuration.yaml`.

The camera's RTSP server accepts one client. Its H.264 stream drops frame boundaries, and its timestamps jump, so Home Assistant's player waits while VLC still shows a picture. The integration registers one `ffmpeg:` producer with go2rtc (`#video=h264#async`). `#async` stamps the frames with the wall clock. On Home Assistant OS and Container, Home Assistant plays `rtsp://127.0.0.1:18554/droprcam_<id>_src`. An external go2rtc server is played from RTSP port 8554 on the same host as its API. Live view, stills, and `camera.record` all use that restream. Do not also open `rtsp://<camera_ip>/stream1` in VLC while Home Assistant is using the camera. That second session is the one the camera cannot serve.

A custom RTSP URL replaces the producer and is passed to go2rtc unchanged. Leave it blank for the re-encoded camera stream.

## Features
- **Camera:** Plays the go2rtc re-encode of `rtsp://<camera_ip>/stream1`.
- **Switch:** Provides a toggle for Night Vision (flips IR cut filter and turns on IR LEDs).
- **Light:** Provides control over the front Status LED ring (Blue, Yellow, Red, White).

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=weegeeday&repository=Droprcam-HACS&category=integration)

Add this repository to your HACS custom repositories list.
Then install the "Droprcam" integration and restart Home Assistant.

## Configuration
Go to **Settings** -> **Devices & Services** and click **Add Integration**. Search for "Droprcam" and provide your camera's IP address.
