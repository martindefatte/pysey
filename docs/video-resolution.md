# Video Resolution Options

The emulator supports multiple video resolutions for development flexibility.

---

## Overview

While real EYESY hardware has a fixed resolution (v2) or limited options (v3), the emulator offers configurable resolution for:

- Testing mode performance at different resolutions
- Matching external display requirements
- Future Syphon/OBS/video pipeline integration
- Development convenience

---

## Available Resolutions

**Menu:** View > Video Resolution

| Resolution | Aspect Ratio | Notes |
|------------|--------------|-------|
| 640 x 480 | 4:3 | Low resolution, fast rendering |
| 720 x 480 | 3:2 | NTSC standard |
| 800 x 600 | 4:3 | SVGA |
| **1280 x 720** | 16:9 | **Default** - matches EYESY hardware |
| 1920 x 1080 | 16:9 | Full HD |

---

## Behavior

### Window Scaling

The emulator window always maintains the correct aspect ratio:
- Resolution sets the **native render size**
- Window can be resized independently
- Content is scaled to fit the window

### Mode Compatibility

Modes receive the selected resolution via `eyesy.xres` and `eyesy.yres`:

```python
def draw(eyesy):
    # Use eyesy.xres and eyesy.yres for resolution-independent drawing
    center_x = eyesy.xres // 2
    center_y = eyesy.yres // 2

    pygame.draw.circle(eyesy.screen, (255, 255, 255), (center_x, center_y), 100)
```

**Best Practice:** Use `eyesy.xres` and `eyesy.yres` instead of hardcoded 1280/720 values.

### Persistence

The selected resolution persists across:
- App restarts
- OS version switches (v2 ↔ v3)

Stored in: `~/Library/Application Support/EYESY Emulator/config.json`

---

## Hardware Comparison

| Feature | EYESY v2 Hardware | EYESY v3 Hardware | Emulator |
|---------|-------------------|-------------------|----------|
| Resolution | Fixed 1280x720 | 5 options via menu | 5 options |
| Change method | N/A | On-device menu | View menu |

---

## Performance Notes

- Higher resolutions require more GPU/CPU
- Some modes may run slower at 1920x1080
- If experiencing lag, try 1280x720 (default)

---

## Recommendations

| Use Case | Recommended Resolution |
|----------|------------------------|
| Development | 1280 x 720 (matches hardware) |
| Performance testing | Try multiple resolutions |
| Recording/streaming | Match your capture resolution |
| Low-end hardware | 640 x 480 or 800 x 600 |
