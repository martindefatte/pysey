# EYESY Hardware Connection Guide

Connect your emulator to real EYESY hardware to push scenes and modes directly.

---

## Overview

The emulator supports SSH/SFTP connections to EYESY hardware for:
- Pushing scenes to hardware
- Pushing modes to hardware
- Backing up scenes and modes from hardware
- Importing scenes and modes from hardware

---

## EYESY OS v2.3 Connection

### Requirements
- EYESY running OS v2.3
- Both devices on the same WiFi network
- Default credentials: `music` / `music`

### Connection Settings

**Menu:** Hardware > EYESY OS v2.3 > Connection Settings...

| Setting | Default | Description |
|---------|---------|-------------|
| Host | `eyesy.local` | Hostname or IP address |
| Username | `music` | SSH username |
| Password | `music` | SSH password |

### Connecting

1. Ensure EYESY is connected to your WiFi network
2. The EYESY supports mDNS, so `eyesy.local` should work
3. If mDNS fails, find the IP address in EYESY's WiFi menu and use that instead

### Available Operations

| Menu Item | Description |
|-----------|-------------|
| Test Connection | Verify connectivity and list modes on device |
| Push Scenes to Hardware | Upload Scenes.csv to device |
| Push Scenes + Modes to Hardware | Upload scenes and any missing modes |
| Backup Scenes from Hardware | Download Scenes.csv from device |
| Backup Scenes + Modes from Hardware | Download all scenes and mode folders |
| Import Scenes from Hardware... | Import scenes with mode reconciliation |
| Import Scenes + Modes from Hardware... | Full import wizard |

### File Locations on v2 Hardware

| Path | Contents |
|------|----------|
| `/sdcard/Scenes.csv` | Scene data (CSV format) |
| `/sdcard/Modes/Python/` | Mode folders |

---

## EYESY OS v3.1 Connection

### Important: SSH is Disabled by Default

**EYESY OS v3.1 has SSH disabled by default.** You must enable it manually before the emulator can connect.

### Enabling SSH on EYESY v3

You'll need a USB keyboard connected to the EYESY.

#### Step 1: Access the Console

1. Connect a USB keyboard to EYESY's USB port
2. Press `ESC` to exit video mode
3. Press `Ctrl+Alt+F3` (or `Ctrl+Option+F3` on Mac keyboards) to access the Linux console

> **Mac Keyboard Note:** The Option key (⌥) is equivalent to Alt. If your function keys control brightness/volume, use `Fn+Ctrl+Option+F3`.

#### Step 2: Login

```
Login: music
Password: music
```

#### Step 3: Enable SSH

Run these commands:

```bash
# Make filesystem writable
sudo mount -o remount,rw /

# Unmask and enable SSH service
sudo systemctl unmask ssh
sudo systemctl enable ssh
sudo systemctl start ssh
```

#### Step 4: Verify SSH is Enabled

```bash
systemctl is-enabled ssh
```

Should return: `enabled`

#### Step 5: Reboot to Apply Changes

Reboot the EYESY to ensure SSH starts properly:

```bash
sudo reboot
```

The device will restart and SSH should be available after boot.

#### Step 6: Return to Video Mode (Alternative)

If you don't want to reboot immediately, you can return to video mode:

Press `Ctrl+Alt+F1` (or `Ctrl+Option+F1`) to return to video output.

However, a reboot is recommended to verify SSH persists.

### Testing SSH from Your Computer

From your Mac's Terminal:

```bash
# Replace with your EYESY's IP address (shown in WiFi menu)
ssh music@192.168.1.106
```

Password: `music`

Quick port check without logging in:
```bash
nc -zv 192.168.1.106 22
```

### Will SSH Stay Enabled After Reboot?

Yes, if you ran `systemctl enable ssh`, it should persist across reboots. The `enable` command creates a startup link.

To verify after reboot, test the SSH connection from your computer.

### Connection Settings

**Menu:** Hardware > EYESY OS v3.1 > Connection Settings...

| Setting | Default | Description |
|---------|---------|-------------|
| Host | (enter IP) | **Must use IP address** (mDNS not supported in v3) |
| Username | `music` | SSH username |
| Password | `music` | SSH password |

> **Note:** Unlike v2, EYESY v3 does not support `eyesy.local` hostname. You must enter the IP address shown in the device's WiFi menu.

### File Locations on v3 Hardware

| Path | Contents |
|------|----------|
| `/sdcard/Scenes/` | Scene folders (`scene-NNNN/`) |
| `/sdcard/Modes/` | Mode folders (no Python subfolder in v3) |
| `/sdcard/System/config.json` | System settings |
| `/sdcard/System/palettes.json` | Custom color palettes |

> **Note:** Unlike v2 which uses `/sdcard/Modes/Python/`, v3 stores modes directly in `/sdcard/Modes/`.

### v2 vs v3 Differences

| Aspect | v2.3 | v3.1 |
|--------|------|------|
| **SSH** | Enabled by default | Disabled by default |
| **Hostname** | `eyesy.local` (mDNS) | IP address only |
| **Modes path** | `/sdcard/Modes/Python/` | `/sdcard/Modes/` |
| **Scenes storage** | Single `Scenes.csv` file | Folder per scene |
| **Scene format** | CSV (Mode,K1-K5,Persist) | JSON (`scene.json`) |
| **Thumbnails** | Not stored | `scene.jpg` (320x240) |
| **Palettes** | Not supported | `fg_palette`, `bg_palette` fields |

---

## Why v3 Removed Access Point Mode

EYESY OS v3 replaced Access Point mode with:

1. **On-screen menu** - Configure WiFi directly on the device using buttons
2. **USB drive support** - Transfer modes and scenes without WiFi
3. **USB Ethernet** - Alternative wired connection method

This simplifies setup for non-technical users but requires the SSH workaround above for advanced access.

---

## Useful CLI Commands

When connected via SSH or console, these commands are helpful:

### System

```bash
# Reboot the device
sudo reboot

# Shutdown the device
sudo shutdown -h now

# Check disk space
df -h

# Make filesystem writable (required for most changes)
sudo mount -o remount,rw /
```

### Services

```bash
# Check if SSH is enabled to start on boot
systemctl is-enabled ssh

# Start/stop/restart SSH
sudo systemctl start ssh
sudo systemctl stop ssh
sudo systemctl restart ssh

# Check running services
systemctl list-units --type=service --state=running
```

### Network

```bash
# Show IP address
ip addr show

# Show WiFi connection status
nmcli dev status

# Connect to a WiFi network
sudo nmcli dev wifi connect "NetworkName" password "password"

# List available WiFi networks
nmcli dev wifi list
```

### Files

```bash
# List modes
ls /sdcard/Modes/Python/

# List scenes (v3)
ls /sdcard/Scenes/

# View scene file (v3)
cat /sdcard/Scenes/scene-0001/scene.json

# View system config (v3)
cat /sdcard/System/config.json
```

---

## Troubleshooting

### Connection Refused

```
ssh: connect to host 192.168.1.106 port 22: Connection refused
```

SSH is not enabled on the device. Follow the "Enabling SSH on EYESY v3" steps above.

### Host Not Found (eyesy.local)

- **v2:** Check that both devices are on the same network
- **v3:** Use IP address instead (mDNS not supported)

### Permission Denied

Verify credentials are `music` / `music` (factory defaults).

### Read-Only Filesystem Error

The EYESY mounts its root filesystem read-only. When enabling SSH:
```bash
sudo mount -o remount,rw /
```

### Can't Find IP Address

- **v2:** Displayed on OSD when connected
- **v3:** Check WiFi menu on device (navigate with buttons)

---

## Backup Notes

When backing up modes from hardware, the emulator automatically skips:
- `__pycache__/` directories (Python bytecode cache)
- `*.pyc` files (compiled Python)

These files are regenerated automatically by Python and are not needed for mode distribution.

---

## Security Notes

The EYESY uses default credentials (`music`/`music`) and has no firewall. Only connect it to trusted networks.

From the official manual:
> "It is strongly recommended to use EYESY only on a trusted network, such as your home WiFi. Connecting it to a public or shared network could allow others to access its files and settings."
