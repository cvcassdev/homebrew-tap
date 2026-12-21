# cvcassdev/homebrew-tap

Personal [Homebrew](https://brew.sh) tap for installing [SDRplay](https://sdrplay.com) software (`SDRconnect` and `RigControl`) on Linux—ideal for immutable distributions like Universal Blue (Aurora, Bluefin, Bazzite) without needing Distrobox or root containers.

## Available Formulae

* **`sdrconnect`** — Installs `SDRconnect`, `RigControl`, `NRSPAdministrator`, and `NRSPUpdater` along with `.desktop` application entries and icons.

## Installation

### 1. Install via Homebrew
```bash
brew install cvcassdev/tap/sdrconnect
```

Or add it to your `Brewfile`:
```ruby
tap "cvcassdev/tap"
brew "cvcassdev/tap/sdrconnect"
```

### 2. Configure USB Permissions (Required for SDRplay Hardware)
Because Homebrew runs in user space without root privileges, you must add the SDRplay `udev` rules once on your host OS so your user account can access connected RSP receivers:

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

### 3. Optional: Unlink Homebrew `systemd`
`sdrconnect` pulls in Homebrew's `systemd` formula for `libudev`. To keep your terminal's `systemctl` command pointed at your host OS's init system:
```bash
brew unlink systemd
```

## Usage

All four applications are added to your desktop application menu and can also be launched directly from your terminal (note the capital letters):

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

### Server Mode
To run SDRconnect in headless server mode in the foreground:
```bash
SDRconnect --server
```

Or run it as a background service that starts automatically at login:
```bash
brew services start cvcassdev/tap/sdrconnect
```

## Extras

* **`extras/rigctld-gui.py`** — Standalone GTK4 front end for configuring, testing, and managing a `rigctld` systemd user service. Automatically detects the `hamlib` binaries installed by Homebrew (`/home/linuxbrew/.linuxbrew/bin`).

  Run directly after downloading (requires host `python3-gobject` and `gtk4`, pre-installed on Aurora/Bluefin):
  ```bash
  python3 rigctld-gui.py
  ```

## Checking for Updates

This formula includes a `livecheck` block that tracks the latest build hash from SDRplay's official Linux installer script:
```bash
brew livecheck cvcassdev/tap/sdrconnect
```

## License

The Homebrew formula and helper scripts in this repository are provided as-is. `SDRconnect` and `RigControl` are proprietary software distributed by [SDRplay Limited](https://sdrplay.com) under the SDRplay End User Licence Agreement.
