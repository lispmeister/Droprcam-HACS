# Changelog

## v1.1.3 (unreleased)

- Changing the model or source reloads either profile and releases the previous profile’s stream. Pro v3 retries setup when go2rtc is unavailable.
- Added a **Camera model** setting to setup and the Configure dialog. It defaults to **Dropcam HD (default)**, which uses the upstream playback, status LED effects (including white), and setup, and needs no go2rtc server. **Dropcam Pro v3** selects the go2rtc playback with the 1920×896 crop, wall-clock timestamps, and the automatic blue status LED.
- `hacs.json` requires Home Assistant 2024.1.0 again. go2rtc and Home Assistant 2026.12.0 or later are needed only for the Dropcam Pro v3 playback.
- Cameras set up with an earlier 1.1.x release of this fork have no model saved, so they use the Dropcam HD behavior until **Dropcam Pro v3** is selected under **Configure**.
- The options dialog works on Home Assistant 2026.12, where `OptionsFlow.config_entry` is read-only.
- Pro v3 has been tested on hardware. Dropcam HD behavior was checked by comparing the code with upstream and by unit tests, not on an HD camera.

## v1.1.2 (2026-12-07)

- On integration startup or reload, the status light requests a snapshot from the configured go2rtc feed. When the first JPEG arrives, it turns the camera LED blue and shows **on** in Home Assistant after the camera acknowledges the command. This works even with no viewer open.
- If the feed or LED command fails, the light retries on subsequent Home Assistant polls. A manual off or color selection takes precedence, including while a snapshot is pending. Automatic checks stop after success or manual control and resume on the next integration load.
- Added regression tests for delayed feed availability, LED command failures, and manual overrides.

## v1.1.1 (2026-12-07)

First release of the Droprcam-HACS fork. Requires Home Assistant 2026.12.0 or later and a configured go2rtc server. [Changes since the upstream fork point](https://github.com/lispmeister/Droprcam-HACS/compare/de6caf4993e97e7ac3c77e50b5579b55fc1ba844...v1.1.1)

### Camera playback

- Live view, snapshots, and recordings share a go2rtc stream for each camera. The integration registers the stream on setup and removes it on unload. Both Home Assistant’s managed go2rtc server and external servers are supported.
- By default, FFmpeg re-encodes the camera feed to H.264, timestamps frames from the wall clock, and crops the top 1920×896 from a 1080p frame. This addresses playback stalls and smeared bottom rows observed with the stock stream. An explicit custom source bypasses these defaults.
- Setup checks the camera’s RTSP port. The Configure dialog lets you change or clear a custom source and reloads the integration. Added tests for stream naming, source selection, and managed and external playback URLs.

### Status LED

- The first turn-on now selects blue. Yellow and red remain available. Removed white from the effect list because it drives the same GPIO levels as off on the Pro v3. The light still starts in the off state in Home Assistant.

### Installation and documentation

- Updated the HACS installation link to open this fork. GitHub Actions now runs the Python stream tests on pushes and pull requests. Added README badges for the tests, both validation workflows, the latest release, license, language, and changelog.
