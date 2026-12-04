# ALPHA OMEGA GRID

Experimental mixed-signal mesh targeting Tiny Tapeout TTIHP27a / IHP SG13CMOS5L, custom GDS, 8x4 tiles, zero external analog pins.

## Target architecture

1500 columns x 600 rows at 1 um pitch; 900,000 vertices, 1,797,900 nearest-neighbor edges, 898,501 square faces. Right edge has 600 injection channels; left edge has 600 sense channels. The two edge selectors are independently addressable. The target is scanned input/output, not simultaneous 600-channel analog access. USB is on the external controller, not the chip.

The generator draws the actual continuous Metal2 mesh as overlapping orthogonal metal strips. These are one electrically connected conductor; finite sheet resistance, parasitic capacitance, the source impedance and return path determine measurable behavior. A normal ideal-net LVS extractor may collapse all intersections to one net; extracted distributed RC is required.

## Current implementation status

- Physical **mesh core** GDS and CSV of 1200 edge contact coordinates, generated in Actions.
- Digital serial address controller RTL and testbench. Frame MSB first: 10-bit right address, 10-bit left address, 8-bit DAC code. Clock on clk; ui[0] data, ui[2] shift enable, ui[1] latch. Valid address reported on uo[0].
- **Not yet implemented:** transistor-level analog switching banks and physical layout, DAC, ADC, return/reference circuitry, complete macro GDS/LEF, power routing, extraction and DRC/LVS. The top-level RTL explicitly does not report ADC data. No fabricated measurements or readiness claim.

The Actions workflow generates and checks geometry, runs the controller test, and uploads the core artifact. Official Tiny Tapeout precheck is gated on complete integrated top-level GDS/LEF and integration manifest. Do not create the manifest until real integration exists.

## Run

    python -m pip install gdstk
    python scripts/generate_grid.py --out build/grid
    iverilog -g2012 -s tb -o build/grid/control_tb src/project.v test/control_tb.v
    vvp build/grid/control_tb

## References

- https://tinytapeout.com/specs/analog/
- https://github.com/TinyTapeout/tt-support-tools/blob/main/tech/ihp-sg13cmos5l/def/tt_block_8x4_pgvdd.def

## Mixed-signal reference and core DRC

The behavioral ngspice reference exercises independent input and output switch banks, an ideal 8-bit DAC voltage source, resistive return/load, distributed R/C assumptions and ideal 8-bit quantization. CI runs a 16x16 model; larger sizes can be specified with --nx and --ny. These are hypothetical parameters, not extracted parasitics or physical converters. The separate core DRC workflow calls the pinned official SG13CMOS5L KLayout rule runner on the bare mesh, not the complete chip. Its reports may contain violations or tool errors. Full macro LVS, PEX, LEF and physical ADC/DAC/MUX remain blocked until a real integrated layout exists.
