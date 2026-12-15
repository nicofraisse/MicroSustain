import CoreMIDI
import SwiftUI

func label(_ endpoint: MIDIEndpointRef) -> String {
  var name: Unmanaged<CFString>?
  MIDIObjectGetStringProperty(endpoint, kMIDIPropertyDisplayName, &name)
  return name?.takeRetainedValue() as String? ?? "MIDI \(endpoint)"
}

final class Bridge: ObservableObject {
  @Published var devices = [MIDIEndpointRef]()
  @Published var input: MIDIEndpointRef = 0
  @Published var mode = Mode(rawValue: UserDefaults.standard.string(forKey: "mode") ?? "") ?? .strip
  @Published var number = 36
  @Published var learning = false
  @Published var active = false
  @Published var events = [String]()
  @Published var error = ""
  var client = MIDIClientRef(), port = MIDIPortRef(), output = MIDIEndpointRef()
  var decoder = Decoder(), mapper = Mapper()
  var generation = 1
  let prefs = UserDefaults.standard

  init() {
    guard
      check(
        MIDIClientCreateWithBlock("MicroSustain" as CFString, &client) { [weak self] notification in
          if notification.pointee.messageID == .msgSetupChanged {
            DispatchQueue.main.async { self?.refresh() }
          }
        }), check(MIDISourceCreate(client, "MicroSustain" as CFString, &output))
    else { return }
    MIDIObjectSetIntegerProperty(output, kMIDIPropertyUniqueID, 0x4D53_7573)
    guard
      check(
        MIDIInputPortCreateWithBlock(client, "Controller" as CFString, &port) {
          [weak self] packets, ref in
          let token = Int(bitPattern: ref)
          let data = packets.unsafeSequence().map { Array($0.bytes()) }
          DispatchQueue.main.async {
            guard let self, self.generation == token else { return }
            for bytes in data { self.receive(bytes) }
          }
        })
    else { return }
    configure(mode)
    refresh()
  }

  func check(_ code: OSStatus) -> Bool {
    if code != 0 { error = "CoreMIDI error \(code)" }
    return code == 0
  }
  func refresh() {
    guard port != 0 else { return }
    devices = (0..<MIDIGetNumberOfSources()).map(MIDIGetSource).filter {
      $0 != output && label($0) != "MicroSustain"
    }
    if input != 0 && devices.contains(input) { return }
    let wanted = prefs.string(forKey: "device")
    let next = devices.first {
      wanted == nil ? label($0).localizedCaseInsensitiveContains("MicroLab") : label($0) == wanted
    }
    connect(next ?? 0)
  }
  func connect(_ id: MIDIEndpointRef) {
    generation += 1
    if input != 0 {
      MIDIPortDisconnectSource(port, input)
      panic()
    }
    input = 0
    decoder = Decoder()
    if id != 0
      && check(MIDIPortConnectSource(port, id, UnsafeMutableRawPointer(bitPattern: generation)))
    {
      input = id
      prefs.set(label(id), forKey: "device")
      error = ""
    }
  }
  func configure(_ newMode: Mode) {
    panic()
    mode = newMode
    prefs.set(mode.rawValue, forKey: "mode")
    assign(prefs.object(forKey: mode.rawValue) as? Int ?? (mode == .control ? 64 : 36))
  }
  func assign(_ value: Int) {
    panic()
    number = value
    prefs.set(value, forKey: mode.rawValue)
    mapper = Mapper(mode: mode, number: UInt8(value))
  }
  @Published var testing = false
  private var testID = 0
  func testNote() {
    guard !testing else { return }
    testing = true
    testID += 1
    let current = testID
    send([144, 60, 48])
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { [weak self] in
      guard let self, self.testID == current, self.testing else { return }
      self.send([128, 60, 0])
      self.testing = false
    }
  }
  func panic() {
    if testing { send([128, 60, 0]); testing = false }
    learning = false
    active = false
    for m in mapper.reset() { send(m) }
  }
  func send(_ bytes: Message) {
    var list = MIDIPacketList()
    let capacity = MemoryLayout<MIDIPacketList>.size
    let sent = withUnsafeMutablePointer(to: &list) { ptr -> OSStatus in
      let start = MIDIPacketListInit(ptr)
      MIDIPacketListAdd(ptr, capacity, start, mach_absolute_time(), bytes.count, bytes)
      return MIDIReceived(output, ptr)
    }
    _ = check(sent)
  }
  func receive(_ bytes: Message) {
    for m in decoder.feed(bytes) {
      if learning && m.count == 3
        && ((mode == .key && m[0] >> 4 == 9 && m[2] > 0) || (mode == .control && m[0] >> 4 == 11))
      {
        assign(Int(m[1]))
      }
      let out = mapper.process(m)
      for msg in out { send(msg) }
      if active != !mapper.down.isEmpty { active = !mapper.down.isEmpty }
      guard m[0] < 248 else { continue }
      let line = describe(m) + (out == [m] ? "" : "  →  " + (out.first.map(describe) ?? "filtered"))
      events = Array(([line] + events).prefix(6))
    }
  }
  func describe(_ m: Message) -> String {
    if m.count == 3 {
      let prefix = "Ch \(1 + (m[0] & 15))  "
      switch m[0] >> 4 {
      case 8, 9: return prefix + "Note \(m[1]) " + (m[0] >> 4 == 8 || m[2] == 0 ? "off" : "on")
      case 11: return prefix + "CC\(m[1]) = \(m[2])"
      case 14: return prefix + "Bend \(Int(m[2])*128 + Int(m[1]) - 8192)"
      default: break
      }
    }
    return m.prefix(12).map { String(format: "%02X", $0) }.joined(separator: " ")
  }
}
