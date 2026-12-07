# Changelog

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
