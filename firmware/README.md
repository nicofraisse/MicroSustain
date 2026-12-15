# HoldLab for MicroLab mk3

> [!WARNING]
> **Experimental, unofficial firmware. Installing it could permanently disable your keyboard.** Recovery is not guaranteed. Use it entirely at your own risk.
>
> This project is provided as is, without warranty. To the fullest extent permitted by law, the authors and contributors accept no responsibility for hardware damage, lost settings or data, repair costs, or other losses arising from its use.

HoldLab turns the physical **Hold** button into a momentary sustain pedal. It targets one specific build of **Arturia MicroLab mk3 firmware 1.0.4**. It is an independent project with no affiliation with Arturia.

| Action | Result during normal play |
| --- | --- |
| Press Hold | Send MIDI CC64 at 127 immediately. |
| Release Hold | Send CC64 at 0 on the channel used for the press. |
| Press Shift + Hold | Hold still controls sustain. Chord programming is removed. |

The Hold LED stays dark during normal operation. Startup and bootloader lights are outside the patch’s control. Once installed, the keyboard sends the messages directly. Select the physical MicroLab input in your DAW and use an instrument that responds to sustain. The MicroSustain app can stay closed.

## Before you consider installing

- **Only the exact stock package below is supported.** Other models, hardware revisions and firmware builds may behave differently. Both the original and modified files report version 1.0.4.
- **Keep the unmodified package separately.** An official firmware update may remove the modification. Review [Arturia’s update and recovery instructions](https://support.arturia.com/hc/en-us/articles/4405748009362-MIDI-Control-Center-MCC-Firmware-Update) before deciding whether to proceed. That page describes the vendor’s procedure for its own firmware.
- **Testing is limited.** On one unit, pressing and releasing Hold produced the expected CC64 pair, notes sustained until release and the LED stayed dark. Recovery mode was accessible before installation. A full restore, simultaneous use of an external pedal and long-term stability remain untested.
- If you prefer to keep the factory firmware, the [macOS app](../README.md#macos-app) can map a key or the pitch strip instead.

## Reproduce the build offline

The repository contains source code and tests. Supply your own original 1.0.4 package from [Arturia](https://www.arturia.com/products/hybrid-synths/microlab-mk3/resources) or a local MIDI Control Center installation. The script never connects to a keyboard, downloads firmware or performs a firmware update.

On macOS with Python 3 and Xcode Command Line Tools, run these commands from the repository root. Installing the Python dependencies requires a network connection unless they are already cached.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r firmware/requirements.txt
.venv/bin/python firmware/holdlab.py
```

By default, the script reads MIDI Control Center’s system-wide copy and runs verification in memory. To use a separate original file, add `--stock "/path/to/original.mcl3"`. Leave the hash checks in place. If the file differs, stop.

**Optional local export.** Adding `--export` writes a package to `firmware/build/` after all checks pass. It refuses to overwrite an existing file. Keep this generated package private. Installing it is a separate, risky operation.

| Package | SHA-256 |
| --- | --- |
| Original 1.0.4 | `db645c16e6aa377d4a120ff0a6512cbf0313d4db1f403831757a138e82f377b7` |
| Experimental HoldLab | `317456e464d4ce3eb29913cb1b631ee60b3cfd327bfbbded0e3702cc89757e17` |

## How it works

The factory firmware toggles Hold on release. The Mac cannot infer the initial press from that behavior. [hold.s](hold.s) handles the debounced button before the firmware processes combinations. It remembers the original MIDI channel, ignores duplicate edges and sets the Hold lamp’s requested brightness to zero.

[holdlab.py](holdlab.py) assembles the patch, checks the package structure and compares the output against the tested build. [simulator.py](simulator.py) runs selected ARM routines from the original and modified packages. It checks 1,024 sustain sequences, 400 key and Hold sequences, LED brightness and the other buttons. It models neither a full boot nor physical USB delivery. Passing these tests cannot establish that an installation will succeed.
