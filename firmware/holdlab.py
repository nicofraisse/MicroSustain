"""Reproduce the experimental MicroLab mk3 Hold modification offline."""

import argparse
import copy
import functools
import hashlib
import io
import json
import operator
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs

from simulator import run_tests

COMPATIBILITY = "Arturia MicroLab mk3 only. Requires the exact supported 1.0.4 firmware package."
WARNING = (
    "Experimental firmware. Installing it could permanently disable your keyboard. "
    "Recovery is not guaranteed. Use it entirely at your own risk."
)
DEFAULT_STOCK = Path(
    "/Library/Arturia/MIDI Control Center/Firmware/microlab-3_Firmware_Update_1.0.4.0.mcl3"
)
EXPORT = (
    Path(__file__).resolve().parent
    / "build"
    / "MicroLab-mk3-HoldLab-Experimental-1.0.4.mcl3"
)
STOCK_SHA256 = "db645c16e6aa377d4a120ff0a6512cbf0313d4db1f403831757a138e82f377b7"
PATCHED_SHA256 = "317456e464d4ce3eb29913cb1b631ee60b3cfd327bfbbded0e3702cc89757e17"
# Exclusive end offsets relative to the MCU flash base. Only copy these spans.
REGIONS = ((0xD474, 0xD478), (0x132C6, 0x132CA), (0x173EA, 0x17440), (0x17440, 0x17454))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def xor(data):
    return functools.reduce(operator.xor, data, 0)


def assemble():
    # Build just our own code. No vendor data is passed to the assembler.
    src = Path(__file__).with_name("hold.s")
    with tempfile.TemporaryDirectory() as temp:
        obj = Path(temp) / "hold.o"
        subprocess.run(
            [
                "xcrun",
                "clang",
                "-target",
                "armv7m-none-eabi",
                "-c",
                str(src),
                "-o",
                str(obj),
            ],
            check=True,
        )
        elf = obj.read_bytes()
    # Read the ELF32 executable section and reject unresolved relocations.
    assert elf[:6] == b"\x7fELF\x01\x01"
    (table,) = struct.unpack_from("<I", elf, 32)
    size, count = struct.unpack_from("<HH", elf, 46)
    sections = [struct.unpack_from("<10I", elf, table + i * size) for i in range(count)]
    assert not any(s[1] in (4, 9) for s in sections)
    (code,) = [elf[s[4] : s[4] + s[5]] for s in sections if s[1] == 1 and s[2] & 4]
    assert len(code) == 0x189A8 - 0xD474
    return code


def unpack(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        meta = json.loads(z.read("info.json"))
        assert meta["version_number"] == "1.0.4" and meta["method"] == "dfu"
        assert (int(meta["vendorid"], 16), int(meta["productid"], 16)) == (7285, 524)
        (file,) = meta["images"]
        assert file["image_num"] == 0 and z.namelist() == [
            "info.json",
            file["file_name"],
        ]
        image = z.read(file["file_name"])
        assert len(image) == 90428
        header = image[:64]
        payload = image[64:]
        assert struct.unpack_from("<HHH", header) == (16, 7285, 524)
        start, end, length = struct.unpack_from("<III", header, 12)
        assert (
            start == 0x08006800
            and end == 0x0801C8FC
            and end - start == length == len(payload)
        )
        assert xor(header) == 0 and xor(payload) == header[24]
        assert struct.unpack_from("<II", payload) == (0x20004000, 0x08006951)
        return image


def wrap(official, image):
    temp = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(official)) as z, zipfile.ZipFile(temp, "w") as new:
        for i in z.infolist():
            new.writestr(
                copy.copy(i), image if i.filename.endswith(".bin") else z.read(i)
            )
    return temp.getvalue()


def build(official):
    if not __debug__:
        raise RuntimeError(
            "Run Python without -O to keep all verification checks active."
        )
    if digest(official) != STOCK_SHA256:
        raise ValueError(
            "Expected the exact stock MicroLab mk3 1.0.4 file. SHA-256 mismatch."
        )
    stock = unpack(official)
    assert wrap(official, stock) == official
    code = assemble()

    def part(a, end):
        return slice(64 + a - 0x6800, 64 + end - 0x6800)

    modified = bytearray(stock)
    permitted = {24, 63}
    for a, end in REGIONS:
        idx = part(a, end)
        modified[idx] = code[a - 0xD474 : end - 0xD474]
        permitted.update(range(idx.start, idx.stop))
    modified[24] = xor(modified[64:])
    modified[63] = xor(modified[:63])
    archive = wrap(official, bytes(modified))
    if digest(archive) != PATCHED_SHA256:
        raise ValueError(
            "Generated file differs from the tested build. No package exported."
        )
    image = unpack(archive)
    assert len(archive) == len(official) and image == modified
    changes = {
        i for i, (before, after) in enumerate(zip(stock, image)) if before != after
    }
    assert changes <= permitted and len(changes) > 0
    assert all(stock[i] == image[i] for i in range(64) if i not in (24, 63))
    assert image[:24] == stock[:24] and image[64 : 64 + 0x150] == stock[64 : 64 + 0x150]
    assert image[part(0x1C210, 0x1C8FC)] == stock[part(0x1C210, 0x1C8FC)]
    # Ensure the package file changed only in the image and the two ZIP CRC fields.
    local = official.index(b"PK\x03\x04", 1)
    central = official.rindex(b"PK\x01\x02")
    allowed_archive = (
        {official.index(stock) + i for i in permitted}
        | set(range(local + 14, local + 18))
        | set(range(central + 16, central + 20))
    )
    assert all(
        i in allowed_archive
        for i, (a, b) in enumerate(zip(archive, official))
        if a != b
    )
    # Decode the final entry points and check the emitted branches against the original ABI.
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

    def decoded(a, end):
        return list(md.disasm_lite(image[part(a, end)], a))

    assert decoded(0xD474, 0xD478)[0][3] == "#0x17440"
    assert decoded(0x132C6, 0x132CA)[0][3] == "#0x173ec"
    assert image[part(0x173EA, 0x173EC)] == stock[part(0x173E2, 0x173E4)]
    calls = [
        int(op[1:], 0) for a, b, ins, op in decoded(0x173EC, 0x17432) if ins == "bl"
    ]
    assert calls == [0x189A8, 0x14356]
    assert [op for a, b, ins, op in decoded(0x17440, 0x17450) if ins == "b.w"] == [
        "#0xd478"
    ]
    print("Verified package structure, checksums and branch targets.")
    print("SHA-256 of modified package", digest(archive))
    # Exercise the actual bytes extracted from each archive.
    run_tests(stock[64:], image[64:])
    return archive


def main():
    parser = argparse.ArgumentParser(description=COMPATIBILITY, epilog=WARNING)
    parser.add_argument(
        "--stock",
        type=Path,
        default=DEFAULT_STOCK,
        help="Local copy of Arturia's original 1.0.4 package",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Write the verified package to firmware/build after the simulation passes",
    )
    args = parser.parse_args()
    print(COMPATIBILITY, file=sys.stderr)
    print(WARNING, file=sys.stderr)
    try:
        if args.stock.stat().st_size != 91061:
            raise ValueError(
                "Unsupported file size. Supply the original MicroLab mk3 1.0.4 package."
            )
        archive = build(args.stock.read_bytes())
        if args.export:
            EXPORT.parent.mkdir(exist_ok=True)
            with EXPORT.open("xb") as file:
                file.write(archive)
            if EXPORT.read_bytes() != archive:
                raise ValueError("Export verification failed. Discard the output.")
            print("Created firmware/build/" + EXPORT.name)
        else:
            print("Verification only. No package exported.")
    except FileExistsError:
        parser.exit(1, "Output already exists. Refusing to overwrite it.\n")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Stopped. {error}\n")
    except AssertionError:
        parser.exit(1, "A firmware check or simulation failed. No package exported.\n")


if __name__ == "__main__":
    main()
