# Changelog

## v1.1.4 (2026-12-18)

This maintenance release improves camera reloads, recording cleanup and control error reporting. HD remains the default. Pro v3 still requires Home Assistant 2026.12 or later and go2rtc.

### Upgrading

Update Droprcam in HACS and restart Home Assistant. Existing v1.1.3 camera models and sources carry over. If a saved address or source is rejected, open **Settings → Devices & services → Droprcam → Configure** to correct it. An `ffmpeg:` source requires Pro v3.

### Fixes

- Release recordings, preloaded playback and pending WebRTC offers when removing a camera or changing profiles. Preserve the preload preference.
- Recover missing Pro streams after go2rtc restarts. Retry cleanup after failed or cancelled setup and report unresolved failures in Home Assistant Repairs. Keep source credentials out of integration error traces.
- Validate the camera address and source in setup and options. Correcting a failed entry can trigger a reload.
- Report failed LED and night vision commands to automations. Night vision starts unknown until a command succeeds. Disabled Pro lights no longer schedule automatic updates, and unsupported effects leave state unchanged.

### Verification

Automated tests cover both profiles on Home Assistant 2026.12 and HD on 2024.1. Earlier Pro playback was tested before and after reload. Live testing of these fixes and physical HD validation remain outstanding.

## v1.1.3 (2026-12-17)

### Upgrading

Update Droprcam in HACS and restart Home Assistant. Your configured cameras and entities carry over.

- **Pro v3 users on v1.1.1 or v1.1.2** should select **Dropcam Pro v3** under **Settings → Devices & services → Droprcam → Configure** after restarting. Earlier stable versions did not save a model, so these entries default to **Dropcam HD**.
- **Beta users** keep the model and custom URL they saved in v1.1.3-beta.1.

### Camera models and playback

- Added **Camera model** to setup and **Configure**. **Dropcam HD** is the default. It plays RTSP directly, supports the white LED effect and works on Home Assistant 2024.1.0 or later without go2rtc.
- **Dropcam Pro v3** requires Home Assistant 2026.12.0 or later and go2rtc. Leave **Custom RTSP URL** blank to use the 1920×896 re-encode with wall-clock timestamps. For a clean 1080p feed from the newer daemon, enter `rtsp://<camera_ip>/stream1` to skip re-encoding and cropping. The LED turns blue after the first snapshot unless you have already set it manually.
- Changing the model or source reloads either profile and releases the previous stream. Pro v3 retries setup when go2rtc is unavailable.
- Fixed the options dialog on Home Assistant 2026.12, where `OptionsFlow.config_entry` is read-only.

### Verification

We confirmed Pro v3 live video in Home Assistant before and after reloading the integration while another RTSP viewer stayed connected. We checked the HD profile against upstream and ran automated tests. Physical HD testing remains outstanding.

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
