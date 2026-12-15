import Foundation

typealias Message = [UInt8]

struct Decoder {
  private var status: UInt8 = 0
  private var pending = Message()
  private var sysex = false

  mutating func feed(_ bytes: Message) -> [Message] {
    var result = [Message]()
    for b in bytes {
      if b >= 0xf8 {
        result.append([b])
        continue
      }
      if sysex && (b < 128 || b == 0xf7) {
        pending.append(b)
        if b == 0xf7 || pending.count == 256 {
          result.append(pending)
          pending = []
        }
        if b == 0xf7 { sysex = false }
        continue
      }
      if b >= 128 {
        sysex = b == 0xf0
        pending = [b]
        status = b
        if sysex { continue }
      } else {
        if pending.isEmpty {
          guard status >= 128 && status < 0xf0 else { continue }
          pending = [status]
        }
        pending.append(b)
      }
      let length: Int
      switch status {
      case 0xc0...0xdf, 0xf1, 0xf3: length = 2
      case 0x80...0xef, 0xf2: length = 3
      default: length = 1
      }
      if pending.count == length {
        result.append(pending)
        pending = []
      }
    }
    return result
  }
}

enum Mode: String, CaseIterable {
  case strip = "Pitch strip"
  case key = "Piano key"
  case control = "CC button"
  case bypass = "Monitor"
}

struct Mapper {
  var mode: Mode = .strip
  var number: UInt8 = 36
  var down = Set<UInt8>()
  var used = Set<UInt8>()

  mutating func process(_ m: Message) -> [Message] {
    guard m.count == 3, m[0] >= 128, m[0] < 240 else { return [m] }
    let ch = m[0] & 15
    let type = m[0] & 240
    used.insert(ch)
    let on: Bool
    switch mode {
    case .strip where type == 224:
      let distance = abs(Int(m[1]) + 128 * Int(m[2]) - 8192)
      on = distance > (down.contains(ch) ? 96 : 384)
    case .key where (type == 144 || type == 128 || type == 160) && m[1] == number:
      if type == 160 { return [] }
      on = type == 144 && m[2] > 0
    case .control where type == 176 && m[1] == number:
      on = m[2] >= 64
    default:
      if type == 176 && [120, 121, 123].contains(m[1]) && down.remove(ch) != nil {
        return [[176 | ch, 64, 0], m]
      }
      return [m]
    }
    guard down.contains(ch) != on else { return [] }
    if on { down.insert(ch) } else { down.remove(ch) }
    return [[176 | ch, 64, on ? 127 : 0]]
  }

  mutating func reset() -> [Message] {
    defer {
      used.removeAll()
      down.removeAll()
    }
    return used.sorted().flatMap { ch -> [Message] in
      [[176 | ch, 64, 0], [176 | ch, 123, 0], [224 | ch, 0, 64]]
    }
  }
}
