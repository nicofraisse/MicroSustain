# MicroSustain

> [!WARNING]
> **Experimental, unofficial firmware. Installing it could permanently disable your keyboard.** Recovery is not guaranteed. Use it entirely at your own risk.
>
> This project is provided as is, without warranty. To the fullest extent permitted by law, the authors and contributors accept no responsibility for hardware damage, lost settings or data, repair costs, or other losses arising from its use.

**For the physical Hold button**, see [HoldLab for MicroLab mk3](firmware/). The experimental patch sends sustain on press and stops it on release, with the Hold LED dark during play. It replaces Shift + Hold chord programming. Only one specific 1.0.4 build is supported. The repository includes the patch source, offline builder and tests. You supply the original Arturia firmware.

## macOS app

Turn your Arturia MicroLab’s pitch strip or any piano key into a virtual sustain pedal. Hold to sustain, release to stop.

MicroSustain is a native macOS app built with SwiftUI and CoreMIDI. It creates a virtual MIDI source called **MicroSustain** and sends sustain (CC64) on the controller’s original MIDI channel. All processing happens locally. The app remembers your input and mapping and keeps the last six events in memory.

### Play

1. Connect the keyboard, open MicroSustain and check the input. Leave the hardware Hold switch off.
2. In Ableton Live, enable Track for the MicroSustain input under Link, Tempo & MIDI if necessary. Set the instrument track’s MIDI From to **MicroSustain** and arm the track. Using All Ins with both ports enabled can double notes and let pitch bend through.
3. Play a chord, move the pitch strip away from centre, and release the keys. Lift your finger from the strip to end sustain. Use an instrument that responds to CC64.

Keep the app running. Closing its window quits the app. To play directly again, select the hardware input on your track.

### Controls

- **Pitch strip** replaces pitch bend with sustain. Returning to centre releases sustain, even with your finger still touching the strip. Requires a self-centring pitch control.
- **Piano key** lets you click Learn and play a key. That MIDI note becomes a silent pedal. Changing keyboard octaves changes which physical key sends that note.
- **CC button** works with a momentary control that sends separate high and low values. A toggle with no finger-up event cannot provide momentary control.
- **Monitor** forwards MIDI unchanged and shows incoming events, newest first.
- **Test note** sends a short middle C on channel 1. Set the track to All Channels to hear it.
- **Panic** releases sustain, sends All Notes Off and centres pitch bend on used channels. Changing mappings also resets those channels.

### Build and test

On macOS with a recent Xcode Command Line Tools installation, run the following from the repository root.

```sh
./build.sh
open build/MicroSustain.app
swiftc Mapper.swift Tests.swift -o build/tests
build/tests
```

The build produces a locally signed app you can copy to Applications. No third-party packages or firmware changes are required.

### Why the app uses another control

The [MicroLab mk3 manual, section 2.5.2.1](https://dl.arturia.net/products/microlab-mk3/manual/microlab-mk3_Manual_1_0_0_EN.pdf#page=13) describes the built-in button as latching. On firmware 1.0.4, we observed sustain messages associated with playing notes and switching Hold off. We could not identify a separate MIDI event for lifting a finger from Hold. Selecting CC64 cannot recover that missing event. This app does not change the physical Hold switch or the keyboard firmware.
