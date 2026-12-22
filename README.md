# DiVA bootloader

USB bootloader for the Boson DiVA.

The bootloader logic is the [tinybx-bootloader](https://github.com/gregdavill/tinyfpga-boot)
Amaranth gateware, included as the `tinybx-bootloader` submodule. This repo
holds the DiVA board description in `diva_bootloader.py`: pins, clocking, USB
identity and flash layout.

## Building

```sh
git submodule update --init --recursive
nix develop ./tinybx-bootloader -c python3 diva_bootloader.py
```

Without nix you need Python 3 with `amaranth`, `amaranth-boards` and `usb-protocol`,
plus Yosys, nextpnr-ecp5 and ecppack on `PATH`. The wrapper puts the submodule and
its vendored LUNA on `sys.path` itself.

The bitstream is written to `build/top.bit`.

`--backend` can select different bootloader modes: `dfu` (default), `uf2`, a comma-separated
list such as `uf2,dfu` for a composite device, or `all`.

## Flash layout

| Address    | Contents                         |
|------------|----------------------------------|
| `0x000000` | Bootloader (This bitstream)      |
| `0x040000` | User gateware                    |

## USB serial number

The DiVA flash (AT25SF081, JEDEC `1F 85 01`) has no factory unique ID.
The USB serial number is read from flash security register 1 (`0x100`).

Provision this UUID with a tool, while the bootloader is running:

```sh
nix develop ./tinybx-bootloader -c python3 tinybx-bootloader/tools/program_security_page.py \
    --vid 0x16d0 --pid 0x0fad
```

Add `--read` to inspect the security register.

## Usage

At power-on the bootloader stays resident and enumerates over USB if any of these
are true:

* the top button is held,
* no valid bitstream is found at `0x40000`,
* the flash Write Enable bit is set.

Otherwise it reboots straight into the user gateware.

The flash Write Enable is always clear on a POR, so checking this flag is a way for a user gateware application to run and stay in the bootloader.

### Using `dfu-util` to load a bitstream

```sh
dfu-util -D new_bitstream.dfu
```
