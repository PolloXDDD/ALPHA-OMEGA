# ALPHA OMEGA physical prototype

Separate experimental branch. Four physical right-edge tri-state binary drivers, a 1200x400 resistive Metal2 mesh, four left-edge input buffers and a digital 4:1 selector, using actual IHP SG13CMOS5L standard cells. This is a **one-bit threshold-readout prototype**, not the final 8-bit DAC/ADC or 1500x600 design. There is no independent analog comparator reference or resistive load. In DC all points of an unloaded connected grid approach the same voltage; only transient measurements may distinguish locations. Not fabrication-ready until official checks and electrical verification succeed.

The original 32-tile envelope is retained in this test branch. The physical generator consumes the pinned PDK GDS/LEF and the official DEF pin template, outputs the actual macro GDS and LEF, and invokes the original Tiny Tapeout workflow. No extra workflows or ideal simulation are needed. The branch does not replace the main design target.

## Dense mesh

1200 columns by 400 rows, 1 um pitch, 0.32 um trace width, 480,000 nodes, 838,400 nearest-neighbor edges and 478,401 square faces. Four contacts per side at rows 0, 133, 266 and 399. The right drivers were moved outside the enlarged mesh and power trunks extended to reach them. The grid occupies about 1199 x 399 um between outer node centers. DRC, electrical connectivity and converter performance must be reverified for this revision.

## Interface

ui[0..3]: active-low enable for right-edge drivers; use one at a time. ui[4]: binary drive. ui[5..6]: left receiver select. uo[0]: binary threshold readout. All unused output pins driven low. No analog external pins.
