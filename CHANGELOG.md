# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-01

First public release.

### Added
- Switch any USB game controller on and off for the whole system by (de)authorizing its
  USB device, as if it had been unplugged.
- Automatic detection of gamepads and joysticks (not tied to one model), including
  controllers behind USB hubs and several identical controllers at once.
- Controllers that were switched off stay in the list (remembered by `VID:PID`).
- GTK 3 window with one switch per controller.
- System-tray icon: closing the window keeps the app running in the tray; the tray menu
  switches each controller directly. `padswitch gui --background` starts it hidden.
- Command line: `list [--json]`, `on`, `off`, `toggle`, `status`.
- Privileged helper run through `pkexec`, installed root-owned, which validates its input,
  never touches hubs, and only disables devices that look like game controllers.
- English and Spanish interface.
- Unit tests against a fake sysfs tree and GitHub Actions CI.
- Imports the controller list from the earlier prototype (`~/.config/controller-switch.json`).
- Release packages built by GitHub Actions on every `v*` tag: `.deb`, `.rpm`, a thin
  `AppImage` and `SHA256SUMS`.
- `padswitch install` / `padswitch uninstall`: system-wide install without `make`
  (used by the AppImage, the packagers and `make install`).
