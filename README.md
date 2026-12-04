# ALPHA OMEGA — full transverse physical access candidate

Target 32 tiles, IHP SG13CMOS5L, 1200 columns by 81 rows, pitch 1 um. The reduced mesh depth makes room for 20 physical banks of 60 channels on EACH long edge. Every one of the 1200 columns has its own driven input contact and sensed output contact, routed through Metal4 and via stacks to Metal2. Each side has 1200 resettable flip-flops and 1200 tristate buffers; 4801 standard-cell instances total including the tie-low. The generator asserts every column is present exactly once on each edge and emits build/edge_access.json. This assertion checks construction records, NOT extracted connectivity.

## Interface

ui[0]: input scan clock; ui[1]: output scan clock; ui[2]: input scan data; ui[3]: output scan data; ui[4]: binary excitation; rst_n: reset both scan chains; uo[0]: threshold readout. All other outputs low. No independent read-disable. Reset before selecting, and shift exactly one high token per chain (never multiple output drivers). The physical chain order is bank-major: stage = 60*bank+slot, column = 20*slot+bank. For stage k after reset, shift one high bit then k zero bits. To change a selection, clear the chain with zeros first. When no output is selected, readout is undriven. Binary excitation and threshold reception, NOT true 8-bit ADC/DAC. A continuous conductive mesh is one ideal LVS net; distributed resistance is not established by the contact count.

The official Tiny Tapeout workflow generates GDS/LEF and invokes precheck and viewer. This revision is a layout candidate; DRC, electrical connectivity (including shorts/opens), LVS, PEX, and multibit conversion are not established. Earlier passing 1200x400 four-contact design is in physical-prototype. No extra workflows.
