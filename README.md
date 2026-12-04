# ALPHA OMEGA transverse access prototype

Physical experimental layout: 32 tiles, 1200 x 400 Metal2 mesh, 480,000 nodes, 958,400 edges and 478,401 square faces. Uses the two long edges for excitation and sensing. 64 physical contacts on each edge at columns 0,19,...,1197, rather than 4. Every contact has a physical tristate driver or threshold receiver and independently programmable select storage. The remaining mesh columns are not individually accessible. The target of 1200 channels per edge and true 8-bit analog conversion is not yet implemented.

The physical generator places actual IHP SG13CMOS5L standard cells: 128 resettable flip-flops, 128 tristate buffers, 64 OR gates and one tie-low cell. It draws the mesh and routes cells and pads in GDS and exports LEF. No additional workflows; original Tiny Tapeout gds/precheck/viewer/docs are used. Electrical connectivity, timing, power distribution and DRC still require verification.

## Interface

- ui[0]: input scan clock; ui[1]: output scan clock.
- ui[2]: input scan data; ui[3]: output scan data.
- ui[4]: binary excitation.
- ui[5]: READ_DISABLE (high disables output tristate bank).
- rst_n: reset both 64-stage scan chains, clearing all Q bits.
- uo[0]: binary threshold readout (not an 8-bit ADC). Other outputs are tied low.

Load each chain with exactly one high bit and all other bits low; shift 64 bits MSB-first in the sense that the first bit reaches stage 63 and the last bit stage 0. Hold READ_DISABLE high while shifting, then release it after the output token is stable. Use only one selected input and output. When disabled, the shared output is undriven; do not interpret it as data. Do not assume functional operation before electrical verification.

The original passing four-contact version is preserved in physical-prototype.
