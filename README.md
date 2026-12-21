# cvcassdev/homebrew-tap

Personal [Homebrew](https://brew.sh) tap for installing [SDRplay](https://sdrplay.com) software (`SDRconnect` and `RigControl`) and desktop launcher utilities on Linux—ideal for immutable distributions like Universal Blue (Aurora, Bluefin, Bazzite) without needing Distrobox or root containers.

## Available Formulae

* **`sdrconnect`** — Installs `SDRconnect`, `RigControl`, `NRSPAdministrator`, and `NRSPUpdater` along with `.desktop` application entries and icons.
* **`brew-desktop`** — Interactive CLI utility to export, create, and remove `.desktop` application menu entries (and icons) for Homebrew formulae and custom scripts.

---

## 1. SDRconnect

### Installation
```bash
brew install cvcassdev/tap/sdrconnect
```

Or add it to your `Brewfile`:
```ruby
tap "cvcassdev/tap"
brew "cvcassdev/tap/sdrconnect"
```

### Configure USB Permissions (Required for SDRplay Hardware)
Because Homebrew runs in user space without root privileges, add the SDRplay `udev` rules once on your host OS so your user account can access connected RSP receivers:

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

### Optional: Unlink Homebrew `systemd`
`sdrconnect` pulls in Homebrew's `systemd` formula for `libudev`. To keep your terminal's `systemctl` command pointed at your host OS's init system:
```bash
brew unlink systemd
```

### Usage
All four applications can be launched from your terminal (note the capital letters) or exported to your desktop application menu using `brew-desktop`:

* **SDRconnect (Main SDR Receiver GUI):**
  ```bash
  SDRconnect
  ```
* **RigControl (CAT / Transceiver Control GUI):**
  ```bash
  RigControl
  ```
* **NRSPAdministrator (Networked nRSP-ST Manager):**
  ```bash
  NRSPAdministrator
  ```
* **NRSPUpdater (nRSP-ST Firmware Updater):**
  ```bash
  NRSPUpdater
  ```

#### Server Mode
To run SDRconnect in headless server mode in the foreground:
```bash
SDRconnect --server
```

Or run it as a background service that starts automatically at login:
```bash
brew services start cvcassdev/tap/sdrconnect
```

### Checking for Updates
`sdrconnect` includes a `livecheck` block (and a weekly GitHub Actions auto-updater) that tracks the latest build hash from SDRplay's official Linux installer script:
```bash
brew livecheck cvcassdev/tap/sdrconnect
```

---

## 2. brew-desktop

On Linux distributions where `/home/linuxbrew/.linuxbrew/share` is not included in `XDG_DATA_DIRS`, `.desktop` files installed by Homebrew won't automatically appear in KDE Plasma or GNOME. `brew-desktop` manages symlinking and creating `.desktop` entries in `~/.local/share/applications/` and refreshes the desktop menu database (`update-desktop-database` and `kbuildsycoca6`).

### Installation
```bash
brew install cvcassdev/tap/brew-desktop
```

### Usage

* **Interactively list and export packaged Homebrew `.desktop` files:**
  ```bash
  brew-desktop --list
  ```
  *(Displays a numbered list of `.desktop` files in `/home/linuxbrew/.linuxbrew/share/applications/` so you can export one, several, or `all`—including matching 64x64 icons.)*

* **Interactively list and remove exported or custom `.desktop` files:**
  ```bash
  brew-desktop --remove
  ```
  *(Displays a numbered list of `.desktop` files in `~/.local/share/applications/` and removes selected symlinks, custom entries, and linked icons.)*

* **Directly export a specific Homebrew `.desktop` file:**
  ```bash
  brew-desktop --export sdrconnect.desktop
  ```

* **Create a custom `.desktop` entry for a Homebrew binary or standalone script:**
  ```bash
  brew-desktop "<AppName>" "[ExecCommand]" "[IconNameOrPath]"
  ```
  Example:
  ```bash
  brew-desktop "Rigctld Control" "python3 /var/home/cvcassdev/rigctld-gui.py" "network-wired"
  ```

---

## Extras

* **`extras/rigctld-gui.py`** — Standalone GTK4 front end for configuring, testing, and managing a `rigctld` systemd user service. Automatically detects the `hamlib` binaries installed by Homebrew (`/home/linuxbrew/.linuxbrew/bin`).

  Run directly after downloading (requires host `python3-gobject` and `gtk4`, pre-installed on Aurora/Bluefin):
  ```bash
  python3 rigctld-gui.py
  ```

## License

The Homebrew formulae and helper scripts in this repository are provided as-is. `SDRconnect` and `RigControl` are proprietary software distributed by [SDRplay Limited](https://sdrplay.com) under the SDRplay End User Licence Agreement.
