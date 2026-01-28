# macOS App Icon Requirements

This document covers the requirements for creating an app icon for the EYESY Emulator macOS application.

---

## File Format

macOS apps use the **Apple Icon Image format** (`.icns`). This is a container format that holds multiple PNG images at different resolutions for different contexts (Dock, Finder, Spotlight, etc.).

**Final file location:** `assets/AppIcon.icns`

---

## Required Sizes

Design your icon at **1024x1024 pixels**, then export at all these sizes:

| Size (px) | Filename | Purpose |
|-----------|----------|---------|
| 16x16 | icon_16x16.png | Finder list view |
| 32x32 | icon_16x16@2x.png | Retina Finder list |
| 32x32 | icon_32x32.png | Finder |
| 64x64 | icon_32x32@2x.png | Retina Finder |
| 128x128 | icon_128x128.png | Finder |
| 256x256 | icon_128x128@2x.png | Retina Finder |
| 256x256 | icon_256x256.png | Finder preview |
| 512x512 | icon_256x256@2x.png | Retina preview |
| 512x512 | icon_512x512.png | App Store / About window |
| 1024x1024 | icon_512x512@2x.png | Retina App Store |

**Note:** The `@2x` suffix indicates Retina (high-DPI) versions. The 32x32 image serves double duty as both `icon_32x32.png` and `icon_16x16@2x.png`.

---

## Creating the .icns File

### Option 1: macOS Built-in Tool (iconutil)

1. Create a folder named `AppIcon.iconset`
2. Add all PNG files with the exact filenames from the table above
3. Run:
   ```bash
   iconutil -c icns AppIcon.iconset -o assets/AppIcon.icns
   ```

### Option 2: Icon Slate (macOS App)

1. Download [Icon Slate](https://www.kodlian.com/apps/icon-slate) from the Mac App Store
2. Drag in your 1024x1024 PNG
3. Export as .icns

### Option 3: Online Converters

- [MakeAppIcon](https://makeappicon.com/) - Upload PNG, download .icns
- [CloudConvert](https://cloudconvert.com/png-to-icns)

---

## Design Guidelines (Apple Human Interface Guidelines)

### Shape

- Design as a **square** - macOS automatically applies the rounded rectangle (squircle) mask
- Don't add your own rounded corners - they'll look wrong when masked
- Fill the entire square; avoid large transparent areas

### Background

- Icons should have a **solid or gradient background**
- Avoid transparency that shows the desktop through your icon
- The background helps the icon stand out in different contexts

### Detail & Legibility

- Design at 1024x1024 with fine detail
- **Test at 16x16** to ensure the icon is still recognizable
- Simplify: the smallest sizes should show the core concept clearly
- Avoid text (illegible at small sizes)

### Style (Modern macOS)

- Subtle **3D depth** - not flat, not overly skeuomorphic
- **Lighting from top-left** - consistent with other macOS icons
- Gentle shadows and highlights
- Avoid harsh gradients or overly glossy effects

### Padding

- Leave approximately **10% margin** inside the squircle for your main graphic
- Don't extend important elements to the very edge

---

## Visual Reference

Modern macOS icons typically feature:
- A recognizable object or symbol
- Subtle depth (not flat)
- A colored or gradient background
- Clean, simple shapes that read well at small sizes

Examples to study: Music.app, Photos.app, Finder, Terminal

---

## Integration

Once you have `AppIcon.icns`, the build script (`setup.py`) will include it automatically. The relevant line:

```python
'iconfile': 'assets/AppIcon.icns',
```

---

## Checklist

- [ ] Design at 1024x1024
- [ ] Test legibility at 16x16
- [ ] Export all 10 required sizes
- [ ] Create .iconset folder with correct filenames
- [ ] Convert to .icns using iconutil
- [ ] Place at `assets/AppIcon.icns`
- [ ] Rebuild app: `python setup.py py2app`
