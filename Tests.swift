import Foundation

@main
struct Tests {
  static func main() {
    var decoder = Decoder()
    precondition(decoder.feed([144, 60]).isEmpty)
    precondition(decoder.feed([248, 90, 61, 0]) == [[248], [144, 60, 90], [144, 61, 0]])
    precondition(decoder.feed([240, 1, 2, 247, 192, 3]) == [[240, 1, 2, 247], [192, 3]])
    var m = Mapper()
    precondition(m.process([224, 0, 64]).isEmpty)
    precondition(m.process([224, 127, 127]) == [[176, 64, 127]])
    precondition(m.process([224, 0, 80]).isEmpty)
    precondition(m.process([225, 0, 0]) == [[177, 64, 127]])
    precondition(m.process([224, 0, 64]) == [[176, 64, 0]])
    precondition(m.reset().contains([177, 64, 0]) && m.down.isEmpty)
    m = Mapper(mode: .key, number: 40)
    precondition(m.process([144, 40, 78]) == [[176, 64, 127]])
    precondition(m.process([144, 41, 78]) == [[144, 41, 78]])
    precondition(m.process([144, 40, 0]) == [[176, 64, 0]])
    precondition(m.process([128, 40, 0]).isEmpty)
    m = Mapper(mode: .control, number: 20)
    precondition(m.process([178, 20, 127]) == [[178, 64, 127]])
    precondition(m.process([178, 20, 0]) == [[178, 64, 0]])
    m = Mapper(mode: .bypass)
    precondition(m.process([224, 0, 10]) == [[224, 0, 10]])
    print("Decoder and mapping tests passed")
  }
}
