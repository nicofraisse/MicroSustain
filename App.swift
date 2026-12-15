import CoreMIDI
import SwiftUI

final class Delegate: NSObject, NSApplicationDelegate {
  let bridge = Bridge()
  func applicationWillTerminate(_ notification: Notification) { bridge.panic() }
  func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

@main
struct MicroSustain: App {
  @NSApplicationDelegateAdaptor(Delegate.self) var delegate
  var body: some Scene {
    Window("MicroSustain", id: "main") {
      Panel(b: delegate.bridge)
    }.windowResizability(.contentSize)
  }
}

struct Panel: View {
  @ObservedObject var b: Bridge
  var help: String {
    switch b.mode {
    case .strip: return "Slide away from centre to sustain. Lift to release."
    case .key: return "Hold the selected key to sustain. The key stays silent."
    case .control: return "Use a button that sends 127 on press and 0 on release."
    case .bypass: return "Pass all messages through unchanged and inspect them below."
    }
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 18) {
      HStack {
        Image(systemName: "pianokeys").font(.largeTitle).foregroundStyle(.mint)
        VStack(alignment: .leading) {
          Text("MicroSustain").font(.title2.bold())
          Text("Virtual output  ·  MicroSustain").foregroundStyle(.secondary)
        }
        Spacer()
        Button("Test note", action: b.testNote).disabled(b.testing)
          .help("Send a short middle C on channel 1 to your DAW")
        Button("Panic", action: b.panic).keyboardShortcut(".", modifiers: .command)
      }
      Picker("Input", selection: Binding(get: { b.input }, set: b.connect)) {
        if b.input == 0 { Text("Waiting for controller…").tag(MIDIEndpointRef(0)) }
        ForEach(b.devices, id: \.self) { id in Text(label(id)).tag(id) }
      }
      if !b.error.isEmpty { Text(b.error).foregroundStyle(.red) }
      Picker("Mode", selection: Binding(get: { b.mode }, set: b.configure)) {
        ForEach(Mode.allCases, id: \.self) { Text($0.rawValue).tag($0) }
      }.pickerStyle(.segmented).labelsHidden()
      if b.mode == .key || b.mode == .control {
        HStack {
          Stepper(
            "\(b.mode == .key ? "Note" : "CC") \(b.number)",
            value: Binding(get: { b.number }, set: b.assign), in: 0...127)
          Button(b.learning ? "Cancel learn" : "Learn") { b.learning.toggle() }
          if b.learning { Text(b.mode == .key ? "Play a key…" : "Press a button…") }
        }
      }
      VStack(alignment: .leading, spacing: 8) {
        HStack {
          Circle().fill(b.active ? Color.mint : Color.secondary).frame(width: 10, height: 10)
          Text(
            b.input == 0
              ? "Disconnected"
              : b.mode == .bypass ? "Monitoring" : b.active ? "Sustain on" : "Sustain off"
          ).font(.headline)
        }
        Text(help)
      }.frame(maxWidth: .infinity, alignment: .leading).padding().background(
        .mint.opacity(0.10), in: RoundedRectangle(cornerRadius: 12))
      VStack(alignment: .leading, spacing: 5) {
        HStack {
          Text("MIDI activity").font(.headline)
          Spacer()
          Button("Clear") { b.events = [] }.buttonStyle(.link)
        }
        if b.events.isEmpty { Text("Waiting for MIDI…").foregroundStyle(.secondary) }
        ForEach(b.events.indices, id: \.self) { i in
          Text(b.events[i]).font(.system(.caption, design: .monospaced)).lineLimit(1)
        }
      }.frame(height: 145, alignment: .topLeading)
      Divider()
      Text(
        "Select MicroSustain as the track’s only MIDI input in your DAW. Keep this window open while playing."
      ).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
    }.padding(24).frame(width: 490)
  }
}
