# Build and install · Arturia MicroLab mk3 only

**Experimental firmware. Installing it could permanently disable your keyboard.** Recovery is not guaranteed. Use it entirely at your own risk.

On macOS, install Python 3, Xcode Command Line Tools and Arturia MIDI Control Center. Run from the repository root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r firmware/requirements.txt
.venv/bin/python firmware/holdlab.py --export
```

The builder checks MIDI Control Center’s original 1.0.4 file, runs the tests and writes the patch to `firmware/build/`. For a separate [Arturia firmware file](https://www.arturia.com/products/hybrid-synths/microlab-mk3/resources), add `--stock "/path/to/original.mcl3"`. Only the exact supported build passes verification.

Keep the original file for recovery. Both versions display 1.0.4. In MIDI Control Center, select **MicroLab mk3 → Device → Firmware Upgrade** and choose the generated `.mcl3` file. Leave USB connected until the update finishes.

[Arturia’s update and recovery guide](https://support.arturia.com/hc/en-us/articles/4405748009362-MIDI-Control-Center-MCC-Firmware-Update) · Tested on one keyboard. Full restore untested.
