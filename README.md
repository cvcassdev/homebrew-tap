# cvcassdev/homebrew-tap

Personal [Homebrew](https://brew.sh) tap for [SDRplay](https://sdrplay.com) software and desktop launcher utilities on Linux. Ideal for immutable distributions such as Universal Blue (Aurora, Bluefin, Bazzite), with no Distrobox or root containers.

| Formula | What it installs |
|---|---|
| `sdrconnect` | `SDRconnect`, `RigControl`, `NRSPAdministrator`, `NRSPUpdater`, with `.desktop` entries and icons |
| `brew-desktop` | Interactive CLI utility to export, create, and remove application menu entries |

## Requirements

- **OS:** Linux
- **Architecture:** `sdrconnect` currently supports **x86_64 (Intel/AMD 64-bit) only**. The formula has an arm64 section, but its checksums are placeholders, so installation on ARM will fail.
- **Root access:** needed once, to add USB permissions

Check your architecture:

```bash
uname -m   # must print x86_64 for sdrconnect
```

## Quick start

### 1. Install

```bash
# sdrconnect: x86_64 only
brew install cvcassdev/tap/sdrconnect
brew install cvcassdev/tap/brew-desktop
```

Or in a `Brewfile`:

```ruby
tap "cvcassdev/tap"
brew "cvcassdev/tap/sdrconnect"   # x86_64 only
brew "cvcassdev/tap/brew-desktop"
```

### 2. Allow USB access

Homebrew can't install system `udev` rules, so add them once on the host:

```bash
sudo tee /etc/udev/rules.d/66-sdrplay.rules <<'EOF'
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="2500",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3000",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3010",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3020",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3030",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3040",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3050",MODE:="0666"
SUBSYSTEM=="usb",ENV{DEVTYPE}=="usb_device",ATTRS{idVendor}=="1df7",ATTRS{idProduct}=="3060",MODE:="0666"
EOF
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Then unplug and reconnect your RSP.

> **Note:** mode `0666` lets any local user or process open the device.

### 3. Add menu entries (optional)

For an interactive, numbered list to choose from, run:

```bash
brew-desktop --list
```

Or export each app directly:

```bash
brew-desktop --export sdrconnect.desktop
brew-desktop --export rigcontrol.desktop
brew-desktop --export nrspadministrator.desktop
brew-desktop --export nrspupdater.desktop
```

### 4. Run

Command names are case-sensitive.

| Command | Purpose |
|---|---|
| `SDRconnect` | Main SDR receiver GUI |
| `RigControl` | CAT / transceiver control GUI |
| `NRSPAdministrator` | Networked nRSP-ST manager |
| `NRSPUpdater` | nRSP-ST firmware updater |

## Server mode

Run headless in the foreground:

```bash
SDRconnect --server
```

Or as a background service that starts at login:

```bash
brew services start cvcassdev/tap/sdrconnect
```

On a machine where nobody logs in, also enable lingering so the service starts at boot:

```bash
loginctl enable-linger $USER
```

## brew-desktop reference

Some desktops don't include `/home/linuxbrew/.linuxbrew/share` in `XDG_DATA_DIRS`, so Homebrew apps don't appear in KDE Plasma or GNOME. `brew-desktop` adds them to `~/.local/share/applications/` and refreshes the menu database.

| Command | Action |
|---|---|
| `brew-desktop --list` | **Interactive:** shows a numbered list of Homebrew entries; export one, several, or `all`, with 64x64 icons |
| `brew-desktop --export <file>.desktop` | Export a specific entry |
| `brew-desktop --remove` | **Interactive:** shows a numbered list of exported and custom entries; remove the ones you select, with linked icons |
| `brew-desktop "<AppName>" "[ExecCommand]" "[IconNameOrPath]"` | Create a custom entry |

Custom entry example:

```bash
brew-desktop "Rigctld Control" "python3 /var/home/cvcassdev/rigctld-gui.py" "network-wired"
```

## Updates

A `livecheck` block and a weekly GitHub Actions auto-updater track the latest build hash from SDRplay's Linux installer script:

```bash
brew livecheck cvcassdev/tap/sdrconnect
```

## Troubleshooting

**`systemctl` resolves to Homebrew's copy.** `sdrconnect` depends on Homebrew's `systemd` for `libudev`. To use your host's command again:

```bash
brew unlink systemd
```

Afterward, check that the apps still launch and detect your radio.

## Extras

`extras/rigctld-gui.py` is a GTK4 front end to configure, test, and manage a `rigctld` systemd user service. It detects Homebrew's `hamlib` binaries automatically. It needs the host's `python3-gobject` and `gtk4` (preinstalled on Aurora and Bluefin):

```bash
python3 rigctld-gui.py
```

## License

The formulae and helper scripts are provided as-is. `SDRconnect` and `RigControl` are proprietary software from [SDRplay Limited](https://sdrplay.com), distributed under the SDRplay End User Licence Agreement.
