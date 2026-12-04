// SPDX-License-Identifier: Apache-2.0
// Digital address control only. The physical mixed-signal integration is pending.
`default_nettype none
module alpha_omega_control (
    input wire clk, rst_n, shift_en, shift_data, latch,
    output reg [599:0] input_select, output_select,
    output reg [7:0] dac_code,
    output reg address_valid
);
    // Frame, MSB first: [right address 10][left address 10][DAC code 8].
    reg [27:0] shift_reg;
    reg [5:0] bit_count;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            shift_reg <= 0; bit_count <= 0; input_select <= 0;
            output_select <= 0; dac_code <= 0; address_valid <= 0;
        end else if (latch) begin
            bit_count <= 0;
            input_select <= 0; output_select <= 0; address_valid <= 0;
            if (bit_count == 28 && shift_reg[27:18] < 600 && shift_reg[17:8] < 600) begin
                input_select <= 600'b1 << shift_reg[27:18];
                output_select <= 600'b1 << shift_reg[17:8];
                dac_code <= shift_reg[7:0]; address_valid <= 1;
            end
        end else if (shift_en) begin
            shift_reg <= {shift_reg[26:0],shift_data};
            if (bit_count < 29) bit_count <= bit_count + 1'b1;
        end
    end
endmodule

module tt_um_polloxddd_alpha_omega (
    input wire VGND, VDPWR,
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire [599:0] input_select, output_select;
    wire [7:0] dac_code;
    wire valid;
    alpha_omega_control ctrl(clk, rst_n, ui_in[2] & ena, ui_in[0], ui_in[1] & ena,
        input_select, output_select, dac_code, valid);
    // No fabricated ADC result: this wrapper is an RTL scaffold only.
    assign uo_out = {6'b0,1'b0,valid & ena};
    assign uio_out = 8'b0;
    assign uio_oe = 8'b0;
endmodule
`default_nettype wire
