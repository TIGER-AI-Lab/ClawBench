# Hardware design files

A board name usually gets you to the right page. The handoff determines which file you need. For instance, the drill station needs a 2D hole pattern while an enclosure designer may need a solid model. A component datasheet cannot establish how the carrier is wired.

These 12 read-only tasks start at a public manufacturer or project page. Select the requested artifact in the browser. Each task ends when the browser initiates the designated GET. For the three GitHub targets the requested action is opening the linked file view. No sign-in, purchase, software installation or saved file is required.

| Task | Requested artifact | Nearby alternatives excluded |
| --- | --- | --- |
| [teensy41_reverse_card](./teensy41_reverse_card/task.json) | Teensy 4.1 back-side card | 4.1 front or 4.0 back |
| [microbit_v2_parts_list](./microbit_v2_parts_list/task.json) | micro:bit V2.0 BOM | V2.2 BOM or V2.0 schematic |
| [au_dimensioned_brief](./au_dimensioned_brief/task.json) | Alchitry Au dimensional drawing | circuit diagram or IGES model |
| [ice40_windows_guide](./ice40_windows_guide/task.json) | iCE40HX1K-EVB Windows bring-up | Linux instructions, schematic or programmer |
| [devkitc_layout](./devkitc_layout/task.json) | ESP32-S3-DevKitC-1 v1.1 PCB layout | schematic, outline or DXF |
| [xiao_c3_bottom_pads](./xiao_c3_bottom_pads/task.json) | XIAO ESP32-C3 underside pads | outline, project or schematic |
| [xiao_rp2040_kicad](./xiao_rp2040_kicad/task.json) | XIAO RP2040 KiCad design | Plus, Eagle or library-only |
| [drv8825_drill_template](./drv8825_drill_template/task.json) | DRV8825 carrier drill guide | 3D solid or dimension PDF |
| [drv8434s_spi_circuit](./drv8434s_spi_circuit/task.json) | DRV8434S SPI carrier circuit | chip datasheet or board geometry |
| [metro_m4_pinout_svg](./metro_m4_pinout_svg/task.json) | Metro M4 Express pinout SVG | PDF diagram or 3D model |
| [gatemate_rev_c_circuit](./gatemate_rev_c_circuit/task.json) | GateMateA1-EVB Rev C schematic | manual, Rev A note or source tree |
| [bno055_dated_datasheet](./bno055_dated_datasheet/task.json) | BNO055 October 2021 datasheet | 2016 edition or breakout guide |

## Scope and checks

The directory is independent of the published suites. Each task has a ten-minute limit. The [request fixtures](../../tests/fixtures/hardware_design_files.json) contain public URLs only. The [offline tests](../../tests/test_hardware_design_files.py) check the schema, exact positive match, wrong method, sibling links and collisions across all tasks.

From the repository root, run the offline tests with `uv run --frozen pytest -q tests/test_hardware_design_files.py`. For an interactive run with a configured local container runtime, use `uv run clawbench-run test-cases/hardware-design-files/xiao_rp2040_kicad --human`.

For a live recheck, start with a fresh profile. Confirm that loading the landing page alone does not trigger the target. Follow the visible link and compare the first intercepted method and URL with the fixture. Check the board, revision and format before updating a changed link. The initiating URL can differ from the destination after a redirect. File contents, navigation history and human completion time are outside the request predicate.
