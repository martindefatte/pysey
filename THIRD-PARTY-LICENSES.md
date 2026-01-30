# Third-Party Licenses

This project uses the following third-party libraries and assets. Each has its own license terms that must be respected when redistributing this software.

---

## Summary

| Package | License | Source |
|---------|---------|--------|
| pygame | LGPL-2.1 | https://github.com/pygame/pygame |
| numpy | BSD-3-Clause | https://github.com/numpy/numpy |
| sounddevice | MIT | https://github.com/spatialaudio/python-sounddevice |
| mido | MIT | https://github.com/mido/mido |
| python-rtmidi | MIT | https://github.com/SpotlightKid/python-rtmidi |
| PyQt6 | GPL-3.0 | https://www.riverbankcomputing.com/software/pyqt/ |
| pyobjc-framework-Cocoa | MIT | https://github.com/ronaldoussoren/pyobjc |
| paramiko | LGPL-2.1 | https://github.com/paramiko/paramiko |
| syphon-python | MIT | https://github.com/cansik/syphon-python |
| aalink | GPL-3.0 | https://github.com/artfwo/aalink |
| JetBrains Mono | OFL-1.1 | https://github.com/JetBrains/JetBrainsMono |
| EYESY OS (palettes) | BSD-3-Clause | https://github.com/critterandguitari/EYESY_OS |
| EYESY Modes v3 | BSD-2-Clause | https://github.com/critterandguitari/EYESY_Modes_OSv3 |
| EYESY Modes v2 | No license declared | https://github.com/critterandguitari/EYESY_Modes_Pygame |

---

## pygame

- **License:** GNU Lesser General Public License v2.1 (LGPL-2.1)
- **Copyright:** Pygame developers
- **Full License:** https://github.com/pygame/pygame/blob/main/docs/LGPL.txt
- **Usage:** Graphics rendering, input handling, audio playback

---

## NumPy

- **License:** BSD 3-Clause License
- **Copyright:** 2005-2024 NumPy Developers
- **Full License:** https://github.com/numpy/numpy/blob/main/LICENSE.txt
- **Usage:** Audio buffer processing, numerical computations

The BSD 3-Clause License requires this notice be included:
> Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met... [see full license at link above]

---

## sounddevice

- **License:** MIT License
- **Copyright:** 2015-2024 Matthias Geier
- **Full License:** https://github.com/spatialaudio/python-sounddevice/blob/master/LICENSE
- **Usage:** Audio input from microphone and audio interfaces

---

## mido

- **License:** MIT License
- **Copyright:** Ole Martin Bjorndalen
- **Full License:** https://github.com/mido/mido/blob/main/LICENSE
- **Usage:** MIDI message parsing

---

## python-rtmidi

- **License:** MIT License
- **Copyright:** 2012-2024 Christopher Arndt
- **Full License:** https://github.com/SpotlightKid/python-rtmidi/blob/master/LICENSE.md
- **Usage:** MIDI device communication backend

---

## PyQt6

- **License:** GNU General Public License v3.0 (GPL-3.0)
- **Copyright:** Riverbank Computing Limited
- **Full License:** https://www.gnu.org/licenses/gpl-3.0.txt
- **Usage:** Native macOS menus, window management, dialogs

**Note:** PyQt6's GPL license requires this project to be distributed under GPL-3.0.

---

## pyobjc-framework-Cocoa

- **License:** MIT License
- **Copyright:** Ronald Oussoren
- **Full License:** https://github.com/ronaldoussoren/pyobjc/blob/master/LICENSE.txt
- **Usage:** macOS native window features (aspect ratio constraint)

---

## paramiko

- **License:** GNU Lesser General Public License v2.1 (LGPL-2.1)
- **Copyright:** Jeff Forcier
- **Full License:** https://github.com/paramiko/paramiko/blob/main/LICENSE
- **Usage:** SSH/SFTP for hardware connection

---

## JetBrains Mono

- **License:** SIL Open Font License v1.1 (OFL-1.1)
- **Copyright:** 2020 The JetBrains Mono Project Authors
- **Full License:** Included at `assets/fonts/OFL.txt`
- **Usage:** Monospace font for OSD overlay text

---

## syphon-python

- **License:** MIT License
- **Copyright:** 2024 Florian Bruggisser
- **Full License:** https://github.com/cansik/syphon-python/blob/main/LICENSE
- **Usage:** Syphon video output for streaming to VJ apps (macOS only)

---

## aalink

- **License:** GNU General Public License v3.0 (GPL-3.0)
- **Copyright:** Artem Popov
- **Full License:** https://github.com/artfwo/aalink/blob/main/LICENSE
- **Usage:** Ableton Link tempo sync (optional)

**Note:** aalink is optional (commented out in requirements.txt). It wraps the Ableton Link C++ SDK, which is dual-licensed under GPL v2+ and a proprietary license.

---

## EYESY™ OS (Critter & Guitari® Firmware)

- **License:** BSD 3-Clause License
- **Copyright:** 2025 Owen Osborn, Critter & Guitari, Inc.
- **Full License:** https://github.com/critterandguitari/EYESY_OS/blob/master/LICENSE.txt
- **Usage:** Color palette definitions adapted from firmware source

---

## EYESY Modes v3 (Official)

- **License:** BSD 2-Clause "Simplified" License
- **Copyright:** Critter & Guitari
- **Full License:** https://github.com/critterandguitari/EYESY_Modes_OSv3/blob/main/LICENSE
- **Usage:** Official v3 modes downloaded via Install Stock Modes

---

## EYESY Modes v2 (Official)

- **License:** No license declared (repository has no LICENSE file)
- **Copyright:** Critter & Guitari (assumed)
- **Source:** https://github.com/critterandguitari/EYESY_Modes_Pygame
- **Usage:** Official v2 modes downloaded via Install Stock Modes

**Note:** No license = All Rights Reserved under copyright law. These modes are downloaded at runtime by user action (git clone from C&G's public GitHub) and are not bundled with the application. Redistribution rights should be clarified with Critter & Guitari.

---

## License Compatibility Note

This project is distributed under GPL-3.0 due to the PyQt6 dependency. All other licenses (MIT, BSD-3-Clause, BSD-2-Clause, LGPL-2.1, OFL-1.1) are compatible with GPL-3.0.
