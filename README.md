# padswitch

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Dylan-0000/padswitch)](../../releases/latest)
![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

An on/off switch for **USB game controllers** on Linux. Flip it off and the whole system
(games, Steam, the desktop) stops seeing the controller, as if you had unplugged it; flip it
on and it is back. No cable pulling, no unbinding drivers by hand.

It works with any USB gamepad or joystick, not one particular model, and it lives in the
system tray so the switch is always one click away.

[Leer en español](README.es.md)

## Features

- Detects USB gamepads/joysticks automatically (also behind hubs; several identical pads
  are told apart by port).
- GTK window with one switch per controller. **Closing the window keeps the app in the
  system tray**; the tray menu toggles each controller directly.
- A controller you switched off stays in the list, so you can switch it back on.
- Command line for scripts and keyboard shortcuts: `list`, `on`, `off`, `toggle`, `status`.
- English and Spanish UI (follows your locale).
- Small and auditable: standard library only, plus system GTK for the GUI.

## How it works

Linux lets you *deauthorize* a USB device through
`/sys/bus/usb/devices/<port>/authorized`. The kernel then tears the device down (its
`/dev/input/js*` and `event*` nodes disappear) while keeping it enumerated, exactly like an
unplug that you can undo. Writing that file needs root, so padswitch does it through a tiny
privileged helper run with `pkexec`; you authenticate each time you flip a switch.

Controllers are recognized by their input capabilities (the `BTN_JOYSTICK`/`BTN_GAMEPAD`
buttons), the same signal the kernel and SDL use to tell a gamepad from a keyboard or mouse.

## Requirements

- Linux with polkit (`pkexec`)
- Python 3.9+
- For the GUI and tray: PyGObject, GTK 3 and AppIndicator bindings.
  On Debian/Ubuntu:

  ```bash
  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
  ```

  Without the AppIndicator bindings the GUI still works, but closing the window quits the
  app instead of hiding it in the tray. On GNOME you also need an AppIndicator/tray
  extension; KDE Plasma supports trays out of the box.

## Download

Grab the package for your system from the **[latest release](../../releases/latest)**
(these links always point to the newest version):

| Your system | Download | Install |
|---|---|---|
| Debian, Ubuntu, Linux Mint, Pop!_OS… | [`padswitch_all.deb`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch_all.deb) | `sudo apt install ./padswitch_all.deb` |
| Fedora, openSUSE… | [`padswitch.noarch.rpm`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch.noarch.rpm) | `sudo dnf install ./padswitch.noarch.rpm` |
| Any x86_64 distro | [`padswitch-x86_64.AppImage`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch-x86_64.AppImage) | `chmod +x padswitch-x86_64.AppImage`, then `sudo ./padswitch-x86_64.AppImage install` once |

Verify a download with the [`SHA256SUMS`](https://github.com/Dylan-0000/padswitch/releases/latest/download/SHA256SUMS)
file: `sha256sum -c --ignore-missing SHA256SUMS`.

Notes:

- The **.deb** is the best-tested route (it is what the author runs). The **.rpm** is built
  automatically and has not been tried on a real Fedora system yet; please report problems.
- The **AppImage** is *thin*: it brings padswitch but uses your system's Python 3 and GTK 3,
  which almost every desktop already has. Switching a controller needs a root-owned helper,
  and root cannot read an AppImage's mount, so `sudo ./padswitch-x86_64.AppImage install` copies
  padswitch into `/usr/local` once. Afterwards you can run either the AppImage or `padswitch`.
- Every release also has GitHub's automatic *Source code* archives.

## Install from source

```bash
git clone https://github.com/Dylan-0000/padswitch.git
cd padswitch
sudo make install            # installs to /usr/local; use PREFIX=/usr to change
```

Remove it with `sudo make uninstall`. To try it without installing: `make run`.

Everything, including the privileged helper, is installed **root-owned**, so `pkexec` never
runs a file you can edit.

## Usage

```bash
padswitch                    # open the window (and tray icon)
padswitch gui --background   # start hidden in the tray, e.g. from autostart
padswitch list               # show controllers and their state
padswitch off                # hide the only controller
padswitch off 054c:0268      # pick one by VID:PID, by number from `list`, or by name
padswitch on  playstation
padswitch toggle
padswitch status             # prints on/off/unplugged; exit code 0 only when on
padswitch list --json
```

To start it with your session, copy the desktop entry and add `--background`:

```bash
mkdir -p ~/.config/autostart
sed 's|^Exec=.*|Exec=padswitch gui --background|' \
  /usr/local/share/applications/padswitch.desktop > ~/.config/autostart/padswitch.desktop
```

## Security model

Only `libexec/padswitch-helper` runs as root, and it is deliberately narrow:

- the bus id and `VID:PID` must match strict patterns, so nothing can leave
  `/sys/bus/usb/devices`;
- the device's real `VID:PID` must match what the caller expected (guards against the
  controller having moved port);
- USB hubs are never touched;
- **disabling** is only allowed for devices that currently look like game controllers, so
  the helper cannot be used to switch off a keyboard or a disk. **Enabling** only restores a
  device.

Please report vulnerabilities privately rather than in a public issue.

## Limitations

- **USB only.** Bluetooth controllers are not handled.
- The off state is not persistent: the kernel authorizes a device again when it is
  replugged or the machine reboots.
- A controller has to be seen while it is on at least once to be remembered. If you switched
  one off before installing padswitch, plug it in again, or add its `VID:PID` to
  `~/.config/padswitch/known.json`.
- Switching a controller off during a game disconnects it just like pulling the cable.
- Tested on KDE Plasma (Wayland) with a PlayStation 3 compatible pad. Reports for other
  controllers and desktops are very welcome.

## Development

```bash
make test        # unit tests, against a fake sysfs tree (never touches your hardware)
make run         # run from the source tree
```

Layout: `src/padswitch/devices.py` (discovery), `privileged.py` (the root part),
`control.py` (pkexec wrapper), `cli.py`, `gui.py`, `i18n.py`; tests live in `tests/`.

## License

[MIT](LICENSE)
