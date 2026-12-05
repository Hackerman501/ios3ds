"""Generate the iOS 1.x device tree from the n45ap template (S5L8900).

iPhone OS 1.x runs on S5L8900 (N45AP / iPod1,1 / iPhone1,1).
This generator produces a minimal device tree compatible with the trap-and-emulate
backend: S5L8900 MMIO accesses fault and are handled by the shim1 data-abort
handler.

The n45ap template is much simpler than n72ap: no I2S, no DMA controllers,
no complex power management, no H.264/scaler/TV-out. Devices present:
  - timer (OSCR + TCU)
  - VIC (PL192 VIC)
  - UART0 (debug console)
  - GPIO
  - CLCD (PL110)
  - NAND/FTL (ADM/FTL)
  - USB OTG (OTG core)
  - Power/Clock/Reset controller
  - Touchscreen (Zephyr/AD7877)
  - Accelerometer (LIS302DL)

Reference: roastme/ios3ds shim/dabt.c MMIO inventory.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from fwlib import appledt  # noqa: E402

# S5L8900 CPU frequency (from iBoot / kernel sources)
CPU_HZ = 412000000          # S5L8900 ARM1136JF-S @ 412 MHz (iPhone OS 1.x)
PERIPH_HZ = CPU_HZ // 4     # Peripheral clock = 103 MHz
TIMER_HZ = 32768            # OSCR (OS Timer) at 32.768 kHz (RTC crystal)

# Carve-outs outside XNU's RAM (iBoot puts these at the top of DRAM):
PRAM = (0x1FFA0000, 0x10000)   # AXI WRAM: persistent panic log, ARM9-readable
VRAM = (0x18000000, 0x300000)  # 3DS VRAM bank 0

# Fake register pages in AXI WRAM (emulated by shim1 data-abort handler)
FAKEIO_BASE = 0x1FFB0000
FAKEIO_PAGES = 24
FAKEIO = [
    "timer", "vic", "gpio", "power", "clkrstgen", "uart0", "clcd",
    "nand", "otg", "touch", "accel",
]

# Nodes to delete (no 3DS counterpart or replaced by our drivers)
DELETE = [
    "arm-io/nand-controller", "arm-io/otg-controller",
    "arm-io/i2c0", "arm-io/i2c1",
    "buttons", "dock", "charger", "backlight",
    "accelerometer",    # LIS302DL on I2C - we may model this via MCU
]

# S5L8900 peripherals have no 3DS counterpart yet, or that ios3ds
# replaces with its own drivers: removed so their kexts never match.
# arm-io 'ranges' rewritten for the 3DS:
#   child 0x00000000.. -> FAKEIO_BASE (fake S5L register pages)
#   child 0x10000000.. -> PA 0x10000000 (identity: real 3DS IO, VRAM, AXI WRAM,
#                         MPCore private region) for ios3ds drivers.
ARMIO_RANGES = [(0x00000000, FAKEIO_BASE, FAKEIO_PAGES * 0x1000),
                (0x10000000, 0x10000000, 0x10000000)]

def armio_child(pa):
    assert FAKEIO_BASE <= pa < FAKEIO_BASE + FAKEIO_PAGES * 0x1000
    return pa - FAKEIO_BASE

# S5L8900 register map (from roastme/ios3ds notes/hw-inventory.md and iBoot)
S5L8900_REG = {
    "timer":    (0x18000000, 0x1000),    # OSCR + TCU
    "vic":      (0x18010000, 0x1000),    # PL192 VIC
    "gpio":     (0x18020000, 0x1000),    # GPIO
    "power":    (0x18030000, 0x1000),    # Power Management
    "clkrstgen":(0x18040000, 0x1000),    # Clock/Reset Generator
    "uart0":    (0x18050000, 0x1000),    # UART0 (debug console)
    "clcd":     (0x18060000, 0x1000),    # PL110 CLCD
    "nand":     (0x18070000, 0x1000),    # NAND/FTL controller
    "otg":      (0x18080000, 0x1000),    # USB OTG
    "touch":    (0x18090000, 0x1000),    # Touchscreen (Zephyr/AD7877)
    "accel":    (0x180A0000, 0x1000),    # Accelerometer (LIS302DL)
}

PAGE_MAP = {}   # node name -> list of fake page indices (filled by generate())

PL192_ID = bytes([0x92, 0, 0, 0, 0x11, 0, 0, 0, 0x04, 0, 0, 0, 0x00, 0, 0, 0,
                  0x0D, 0, 0, 0, 0xF0, 0, 0, 0, 0x05, 0, 0, 0, 0xB1, 0, 0, 0])


def _u32(v):
    return struct.pack("<I", v)


def _fill_str(node, name, text):
    old = node.get(name)
    if old is None:
        return
    raw = text.encode()[: len(old) - 1]
    node.set(name, raw + b"\0" * (len(old) - len(raw)))


def _set_same_size(node, name, value):
    old = node.get(name)
    if old is None:
        raise KeyError("template lacks %s" % name)
    if len(old) != len(value):
        raise ValueError("%s: size %d != template %d" % (name, len(value), len(old)))
    node.set(name, value)


def fakeio_image():
    """Initial contents of the fake register pages (loaded by ARM9 at FAKEIO_BASE)."""
    img = bytearray(FAKEIO_PAGES * 0x1000)
    # VIC PrimeCell IDs
    for page in PAGE_MAP.get("vic", []):
        img[page * 0x1000 + 0xFE0: page * 0x1000 + 0x1000] = PL192_ID
    # CLCD initial state (PL110 as iBoot leaves it)
    if "clcd" in PAGE_MAP:
        base = PAGE_MAP["clcd"][0] * 0x1000
        # PL110 registers: LCDTiming0, LCDTiming1, LCDTiming2, LCDTiming3
        # LCDControl, LCDStatus, LCDInterruptClr, LCDInterruptSet, LCDInterruptMask
        # LCDMuxControl, LCDStartAddr, LCDCursorStartAddr, LCDCursorPos, LCDCursorSize
        # LCDPaletteAddr (not used in 18/24/32bpp)
        struct.pack_into("<I", img, base + 0x00, 0x1313A4C4)  # LCDTiming0
        struct.pack_into("<I", img, base + 0x04, 0x05050600)  # LCDTiming1
        struct.pack_into("<I", img, base + 0x08, 0x071F1800)  # LCDTiming2
        struct.pack_into("<I", img, base + 0x0C, 0x00000000)  # LCDTiming3
        struct.pack_into("<I", img, base + 0x10, 0x00000001)  # LCDControl: LCDEN=1
        struct.pack_into("<I", img, base + 0x14, 0x00000000)  # LCDStatus
        struct.pack_into("<I", img, base + 0x18, 0x00000000)  # LCDInterruptClr
        struct.pack_into("<I", img, base + 0x1C, 0x00000000)  # LCDInterruptSet
        struct.pack_into("<I", img, base + 0x20, 0x00000000)  # LCDInterruptMask
        struct.pack_into("<I", img, base + 0x24, 0x00000000)  # LCDMuxControl
        struct.pack_into("<I", img, base + 0x28, 0x18000000)  # LCDStartAddr (VRAM)
        struct.pack_into("<I", img, base + 0x2C, 0x00000000)  # LCDCursorStartAddr
        struct.pack_into("<I", img, base + 0x30, 0x00000000)  # LCDCursorPos
        struct.pack_into("<I", img, base + 0x34, 0x00000000)  # LCDCursorSize
    return bytes(img)


def generate(template, lay, phys_base, virt_base, mem_size, kernel_len, debug_enabled=True,
             lenient=False, extra_delete=()):
    root = appledt.parse(template)
    chosen = root.find("chosen")
    _set_same_size(chosen, "debug-enabled", _u32(1 if debug_enabled else 0))
    _fill_str(chosen, "firmware-version", "ios3ds-loader")
    _fill_str(root, "serial-number", "IOS3DS000001")
    _fill_str(root, "mlb-serial-number", "IOS3DS000001")
    _fill_str(root, "model-number", "MC086")
    _fill_str(root, "region-info", "LL/A")
    _fill_str(root, "platform-name", "s5l8900x")
    _fill_str(root, "config-number", "ios3ds")

    # 'secure-root-prefix = md' makes an md root wait for a SecureRoot
    # callback (img3-signed restore ramdisk check) that no driver here provides
    root.delete("secure-root-prefix")

    mm = chosen.find("memory-map")
    entries = [
        ("DeviceTree", lay["devtree_pa"], lay["bootargs_pa"] - lay["devtree_pa"]),
        ("BootArgs", lay["bootargs_pa"], 0x1000),
    ]
    if lay.get("ramdisk_len"):
        entries.append(("RAMDisk", phys_base, lay["ramdisk_len"]))
    slots = [p for p in mm.props if p[0].startswith("MemoryMapReserved-")]
    slots.sort(key=lambda p: int(p[0].split("-")[1]))
    for (name, pa, ln), slot in zip(entries, slots):
        slot[0] = name
        slot[1] = struct.pack("<II", pa, ln)

    _set_same_size(root.find("memory"), "reg", struct.pack("<II", phys_base, mem_size))
    _set_same_size(root.find("pram"), "reg", struct.pack("<II", *PRAM))
    _set_same_size(root.find("vram"), "reg", struct.pack("<II", *VRAM))

    for path in list(DELETE) + list(extra_delete):
        parent_path, _, leaf = path.rpartition("/")
        parent = root.find(parent_path) if parent_path else root
        child = parent.find(leaf) if parent else None
        if child is None:
            if lenient:
                print("[dtgen1] no node /%s to delete (older firmware)" % path)
                continue
            raise KeyError("dtgen1: no node /%s to delete" % path)
        parent.children.remove(child)

    armio = root.find("arm-io")
    if armio is not None:
        armio.set("ranges", b"".join(struct.pack("<III", *r) for r in ARMIO_RANGES))

    # Every reg window of these nodes -> its own fake page(s)
    fake = {}
    next_page = 0
    PAGE_MAP.clear()
    for name in FAKEIO:
        node = root.find("arm-io/" + name)
        if node is None:
            if lenient:
                print("[dtgen1] no node /arm-io/%s to back with a fake page (lenient)" % name)
                continue
            raise KeyError("dtgen1: no node /arm-io/%s to back with a fake page" % name)
        reg = node.get("reg")
        out = b""
        for i in range(0, len(reg), 8):
            child, size = struct.unpack_from("<II", reg, i)
            if child not in fake:
                fake[child] = next_page
                next_page += (size + 0xFFF) // 0x1000
            PAGE_MAP.setdefault(name, []).extend(range(fake[child], fake[child] + (size + 0xFFF) // 0x1000))
            out += struct.pack("<II", armio_child(FAKEIO_BASE + fake[child] * 0x1000), size)
        _set_same_size(node, "reg", out)
    if next_page > FAKEIO_PAGES:
        raise AssertionError("fake IO pages overflow (%d > %d)" % (next_page, FAKEIO_PAGES))

    cpu = root.find("cpus/cpu0")
    for name, hz in (("clock-frequency", CPU_HZ), ("bus-frequency", CPU_HZ // 2),
                     ("peripheral-frequency", PERIPH_HZ), ("memory-frequency", CPU_HZ),
                     ("fixed-frequency", 24000000), ("timebase-frequency", TIMER_HZ)):
        _set_same_size(cpu, name, _u32(hz))

    return appledt.serialise(root)
