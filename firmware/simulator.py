"""Offline MicroLab mk3 simulation. Never connects to a device."""

import struct

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

ROM = 0x08000000
RAM = 0x20000000
LED = RAM + 0x1ADC
STATE = RAM + 0x1C20
EVENT = RAM + 0x3000
SHIFT = RAM + 0x1AD8
END = ROM + 0x6000


class Board:
    """Run selected Thumb routines with initialized test RAM and mocked peripherals."""

    def __init__(self, firmware):
        self.cpu = c = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        c.mem_map(ROM, 0x20000)
        c.mem_map(RAM, 0x4000)
        c.mem_write(ROM + 0x6800, firmware)
        self.midi = []
        self.keys = []
        self.lights = []
        c.mem_write(RAM + 4, bytes(c.mem_read(ROM + 0x1C210, 0x6EC)))
        c.mem_write(RAM + 0xD18, struct.pack("<4H", 0x404, 0x405, 0x406, 0x407))
        # Set the virtual method table, normal play mode, and LED scheduler slots.
        self.word(RAM + 0x1C30, ROM + 0x1B870)
        c.mem_write(RAM + 0x1A3C, b"\x01")
        for index in range(3):
            self.word(LED + 0x70 + 4 * index, RAM + 0x3100 + index * 16)
            c.mem_write(RAM + 0x3106 + index * 16, b"\x0f")
        self.word(RAM + 0x54, ROM + 0xD475)
        # Use the firmware's actual three-byte MIDI and USB-MIDI packet formatters.
        # Replace just the final queue with an instrumented endpoint.
        self.word(RAM + 0x2C, ROM + 0xC781)
        self.word(RAM + 0x940, RAM + 0x1168)
        self.word(RAM + 0x1168, ROM + 0x1B228)
        self.word(RAM + 0x116C, RAM + 0x3300)
        self.word(RAM + 0x3300, RAM + 0x3310)
        self.word(RAM + 0x3314, ROM + 0x6105)
        # Set the 25-key range and middle C offset from the mk3 constructor.
        c.mem_write(RAM + 0x1CEC, bytes([25, 12]))
        c.mem_write(RAM + 0x1CFD, bytes([4]) + b"\x80" * 25)
        for offset in (0xF794, 0x6104, 0x158A0, 0x12914, 0x16D0C):
            c.hook_add(
                UC_HOOK_CODE, self.boundary, begin=ROM + offset, end=ROM + offset
            )

        # Register the stock button combination recognizer using the ROM defaults.
        self.word(RAM + 0x1988, RAM + 0x1954)
        self.word(RAM + 0x3FF8, 500)
        self.run(0x128FC, RAM + 0x1954, RAM + 0x640, ROM + 0x1BDF8, ROM + 0x1BDFC)

    def word(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def boundary(self, c, address, size, unused):
        a = c.reg_read(UC_ARM_REG_R0)
        if address == ROM + 0x6104:
            assert c.reg_read(UC_ARM_REG_R2) == 4
            packet = bytes(c.mem_read(c.reg_read(UC_ARM_REG_R1), 4))
            assert packet[0] == packet[1] >> 4
            self.midi.append(packet[1:])
            c.reg_write(UC_ARM_REG_R0, 1)
        elif address == ROM + 0xF794:
            self.lights.append((a, c.reg_read(UC_ARM_REG_R1)))
        elif address == ROM + 0x16D0C:
            # Inspect the normal key handler up to the note engine boundary.
            self.keys.append(
                (
                    c.reg_read(UC_ARM_REG_R7),
                    c.reg_read(UC_ARM_REG_R4),
                    c.reg_read(UC_ARM_REG_R6),
                    len(self.midi),
                )
            )
            c.reg_write(UC_ARM_REG_PC, ROM + 0x16C9D)
            return
        elif address == ROM + 0x12914:
            # Skip timer registration within the combination recognizer's constructor.
            c.reg_write(UC_ARM_REG_PC, ROM + 0x12927)
            return
        # The note engine, hardware GPIO and USB transport are not modeled.
        c.reg_write(UC_ARM_REG_PC, c.reg_read(UC_ARM_REG_LR))

    def run(self, offset, *args):
        c = self.cpu
        c.reg_write(UC_ARM_REG_SP, RAM + 0x3FF8)
        c.reg_write(UC_ARM_REG_LR, END + 1)
        for reg, value in zip(
            [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3], args
        ):
            c.reg_write(reg, value)
        c.emu_start(ROM + offset + 1, END, count=5000)
        assert (
            c.reg_read(UC_ARM_REG_PC) == END
            and c.reg_read(UC_ARM_REG_SP) == RAM + 0x3FF8
        )

    def button(self, down, shift=False):
        self.cpu.mem_write(SHIFT, bytes([shift]))
        self.dispatch(1, down)

    def dispatch(self, number, down):
        self.cpu.mem_write(EVENT, struct.pack("<HBx", number, down))
        self.run(0x132B4, EVENT)

    def channel(self, index):
        self.cpu.mem_write(STATE + 8, struct.pack("<H", (32767 * index + 7) // 15))

    def key(self, index, down):
        self.cpu.mem_write(
            EVENT, struct.pack("<HBBBx", 0, index, 96 if down else 0, down)
        )
        self.run(0x133F4, EVENT)

    def latch_and_led(self):
        return (
            int.from_bytes(self.cpu.mem_read(STATE, 2), "little") != 0,
            self.cpu.mem_read(LED + 0x69, 1)[0],
        )

    def flush_leds(self):
        self.run(0x140C0, LED, RAM + 0x3200)


def run_tests(stock, patched):
    if not __debug__:
        raise RuntimeError("Run without -O so assertions are active.")
    original = Board(stock)
    for down, expected in [
        (1, (False, 0)),
        (0, (True, 100)),
        (1, (True, 100)),
        (0, (False, 0)),
    ]:
        original.button(down)
        assert original.latch_and_led() == expected
    print("Stock: press leaves latch unchanged. Release toggles latch and LED.")
    original.flush_leds()
    startup = Board(patched)
    startup.cpu.mem_write(RAM + 0x1A3C, bytes([0]))
    startup.button(1)
    startup.button(0)
    assert not startup.midi
    # Even a direct call through the old jump table must return normally.
    fallback = Board(patched)
    for shift in (0, 1):
        fallback.cpu.mem_write(SHIFT, bytes([shift]))
        for down in (1, 0):
            fallback.cpu.mem_write(EVENT, struct.pack("<HBx", 1, down))
            fallback.run(0x173AC, RAM + 0x1A1C, EVENT)
            assert fallback.latch_and_led() == (False, 0)
            assert not fallback.midi
    print("Direct calls to the old Hold handler returned without latching.")
    for sequence in ((0, 1, 1, 0), (0, 1, 0, 1), (1, 0, 1, 0), (1, 0, 0, 1)):
        combo = Board(patched)
        combo.cpu.mem_write(RAM + 0x63E, struct.pack("<H", 8192))
        for index, key in enumerate(sequence):
            combo.dispatch(key, int(index < 2))
            if key == 1 and index < 2:
                assert combo.midi == [bytes([0xB0, 64, 127])]
        assert combo.midi == [bytes([0xB0, 64, 127]), bytes([0xB0, 64, 0])]
        assert combo.latch_and_led() == (False, 0)
    print("HoldLab: startup suppression and four Shift/Hold edge orderings passed.")
    trial = Board(patched)
    count = 0
    for ch in range(16):
        for other in range(16):
            for shift_press in [False, True]:
                for shift_release in [False, True]:
                    trial.midi.clear()
                    trial.channel(ch)
                    trial.button(1, shift_press)
                    assert trial.midi == [bytes([0xB0 + ch, 64, 127])]
                    assert trial.latch_and_led() == (False, 0)
                    trial.button(1, shift_press)
                    trial.channel(other)
                    trial.button(0, shift_release)
                    trial.button(0, shift_release)
                    assert trial.midi == [
                        bytes([0xB0 + ch, 64, 127]),
                        bytes([0xB0 + ch, 64, 0]),
                    ]
                    assert trial.latch_and_led() == (False, 0)
                    count += 1
    print(
        f"HoldLab: {count} press/release sequences passed. CC64 127 then 0 on the original channel."
    )
    playing = Board(patched)
    for ch in range(16):
        playing.channel(ch)
        for key in range(25):
            playing.midi.clear()
            playing.keys.clear()
            playing.key(key, 1)
            playing.button(1)
            assert playing.midi == [bytes([0xB0 + ch, 64, 127])]
            playing.key(key, 0)
            playing.button(0)
            assert playing.midi == [
                bytes([0xB0 + ch, 64, 127]),
                bytes([0xB0 + ch, 64, 0]),
            ]
            other = (key + 1) % 25
            playing.key(other, 1)
            playing.key(other, 0)
            assert playing.keys == [
                (48 + key, 1, 96, 0),
                (48 + key, 0, 0, 1),
                (48 + other, 1, 96, 2),
                (48 + other, 0, 0, 2),
            ]
            assert playing.latch_and_led() == (False, 0)
    print(
        "400 key/Hold interleavings passed up to the note engine input (25 keys x 16 channels)."
    )
    for i, pin in enumerate((0, 1, 3, 2)):
        for val in range(101):
            trial.run(0x13F58, LED, i, val)
            trial.flush_leds()
            assert trial.cpu.mem_read(RAM + 0xD20 + pin, 1)[0] == (
                0 if i == 1 else min(val // 2, 45)
            ), (i, val)
            # Direct checks cover the second lamp path used by blinking.
            trial.cpu.mem_write(EVENT, struct.pack("<HB", i, val))
            trial.run(0xD474, EVENT, EVENT + 2)
            assert trial.cpu.mem_read(RAM + 0xD20 + pin, 1)[0] == (
                0 if i == 1 else min(val // 2, 45)
            ), (i, val)
    assert not any(i == 0x405 and v for i, v in trial.lights)
    for tick in range(100):
        trial.run(0xD408)
    assert {i for i, v in trial.lights if v} == {0x404, 0x406, 0x407}
    print("HoldLab: 404 LED values per path and 100 brightness timer ticks passed.")
    print("Only the Hold lamp was clamped off.")
    for identifier in (0, 2, 3):
        states = []
        for firmware in (stock, patched):
            board = Board(firmware)
            board.cpu.mem_write(RAM + 0x63E, struct.pack("<H", 8192))
            board.dispatch(identifier, 1)
            board.dispatch(identifier, 0)
            states.append(
                (
                    board.midi,
                    board.cpu.mem_read(LED + 0x68, 4),
                    board.cpu.mem_read(RAM + 0x1CFC, 1),
                    board.cpu.mem_read(RAM + 0x195C, 4),
                )
            )
        assert states[0] == states[1], identifier
    print("Shift and both octave buttons matched stock for single press/release tests.")
    print(
        "Offline tests passed. These checks do not test physical hardware or recovery."
    )
