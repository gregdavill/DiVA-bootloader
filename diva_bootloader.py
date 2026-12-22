#!/usr/bin/env python3
"""DiVA bootloader: the tinybx-bootloader gateware targeted at Boson DiVA.

All bootloader logic lives in the `tinybx-bootloader` submodule; this file
describes the DiVA platform (pins, clocking, USB identity, flash layout).

    python3 diva_bootloader.py [--backend dfu|uf2|uf2,dfu|all]
"""

import argparse
import sys
from pathlib import Path

_TINYBX = Path(__file__).resolve().parent / "tinybx-bootloader"
sys.path[:0] = [str(_TINYBX), str(_TINYBX / "vendor" / "luna")]

from amaranth import *                                          # noqa: E402
from amaranth.build import Resource, Subsignal, Pins, PinsN, Attrs, Clock  # noqa: E402
from amaranth.vendor import LatticeECP5Platform                 # noqa: E402
from amaranth_boards.resources import DirectUSBResource, RGBLEDResource  # noqa: E402

from build import build                                         # noqa: E402
from gateware.boards import Backend, BoardConfig, SerialSource  # noqa: E402
from gateware.platforms import ECP5Mixin                        # noqa: E402
from gateware.staysource import ButtonStaySource, WriteEnableStaySource  # noqa: E402


# User gateware sit at this address. 
# Bootloader bitstream boots it via --bootaddr.
DIVA_SLOT1_OFFSET = 0x40000


class DiVA_R0P3_Platform(ECP5Mixin, LatticeECP5Platform):
    """Boson DiVA r0.3 Hardware"""

    device      = "LFE5U-25F"
    package     = "MG285"
    speed       = "8"
    default_clk = "clk48"

    usb_phy     = "gateware_fs"
    flash_clk   = "usrmclk"

    resources = [
        Resource("clk48", 0, Pins("M1", dir="i"), Clock(48e6), Attrs(IO_TYPE="LVCMOS18")),

        # PROGRAMN: pulling it low reloads the FPGA from flash.
        Resource("reconfigure", 0, PinsN("V17", dir="o"), Attrs(IO_TYPE="LVCMOS33", OPENDRAIN="ON")),

        # Top/A button
        Resource("button", 0, PinsN("F2", dir="i"),Attrs(IO_TYPE="LVCMOS18", PULLMODE="UP")),

        # USB switch
        Resource("usb_sw", 0,
            Subsignal("sel", Pins("F15", dir="o")),  # Low: Boson, High: FPGA
            Subsignal("oe",  PinsN("G15", dir="o")),
            Attrs(IO_TYPE="LVCMOS33"),
        ),

        RGBLEDResource(0, r="L16", g="J16", b="J16", invert=True, attrs=Attrs(IO_TYPE="LVCMOS33")),
        DirectUSBResource(0, d_p="G16", d_n="K15", pullup="H16", attrs=Attrs(IO_TYPE="LVCMOS33")),

        # Boson camera reset, active low. Driven open drain: low or released.
        Resource("boson_reset", 0, Pins("B2", dir="oe"),
                 Attrs(IO_TYPE="LVCMOS18", SLEWRATE="SLOW")),

        # Config flash: cs + dq on the real balls; clk driven via USRMCLK.
        Resource("spi_flash_4x", 0,
            Subsignal("cs", PinsN("U17", dir="o")),
            Subsignal("dq", Pins("U18 T18 R18 N18", dir="io")),
            Attrs(IO_TYPE="LVCMOS33"),
        ),
    ]

    connectors = []

    # Board specific configurations
    def create_clocks(self, m):
        super().create_clocks(m)
        # Hold the camera in reset for as long as the bootloader is loaded;
        # the user gateware releases it after reconfiguring.
        boson_reset = self.request("boson_reset", 0, dir="oe")
        m.d.comb += [
            boson_reset.o.eq(0),
            boson_reset.oe.eq(1),
        ]

    def configure_usb(self, m):
        usb_sw = self.request("usb_sw", 0, dir={"sel": "o", "oe": "o"})
        m.d.comb += [
            usb_sw.sel.o.eq(1),
            usb_sw.oe.o.eq(1),
        ]


board = BoardConfig(
    name="diva",
    platform=DiVA_R0P3_Platform,
    vid=0x16d0,     # MCS Electronics
    pid=0x0fad,     # Assigned to DiVA DFU
    manufacturer="Get Labs",
    board_id="DiVA-r0.3",
    model="Boson DiVA r0.3",
    url="https://github.com/gregdavill/DiVA-bootloader",
    scsi_vendor="DIVA",
    scsi_product="UF2 Bootloader",
    # The AT25SF081 (JEDEC 1F 85 01) has no unique ID; the board UUID is
    # provisioned into security register 1 at 0x100: 1 << (8 + 0).
    serial_source=SerialSource.SECURITY_PAGE,
    security_page_addr_offset_bits=0,
    backend=Backend.DFU,
    reload_slot=1,
    reload_image_offset=DIVA_SLOT1_OFFSET,
    stay_sources=(ButtonStaySource, WriteEnableStaySource),
    ecppack_opts="--compress --freq 38.8",
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the DiVA bootloader bitstream")
    parser.add_argument("--backend", default=None,
                        help="USB personality: 'dfu' (default), 'uf2', a "
                             "comma-separated list for a composite device "
                             "(e.g. 'uf2,dfu'), or 'all'.")
    parser.add_argument("--build-dir", default="build",
                        help="Output directory (default: build)")
    args = parser.parse_args()

    if args.backend == "all":
        board.backend = list(Backend)
    elif args.backend and "," in args.backend:
        board.backend = [Backend(v) for v in args.backend.split(",")]
    elif args.backend:
        board.backend = Backend(args.backend)

    build(board, build_dir=args.build_dir)
