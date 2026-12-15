/***************************************************************************
* Copyright (c) 2026 Arthur Skeete e Vinicius de Lima
* SPDX-License-Identifier: GPL-3.0-only
*
* Module: NeuronAccelerator.sv
*
* Description:
*
* Purely combinational 2-input artificial neuron accelerator:
* y = max(0, x1 * w1 + x2 * w2) with signed 8-bit inputs/weights,
* two parallel signed 16-bit products, explicit 32-bit sign extension
* prior to addition (preventing 16-bit overflow on +32768), and ReLU.
***************************************************************************/

module NeuronAccelerator
(
    input  logic signed [7:0]  x1_i,
    input  logic signed [7:0]  w1_i,
    input  logic signed [7:0]  x2_i,
    input  logic signed [7:0]  w2_i,
    output logic signed [31:0] y_o
);

    logic signed [15:0] prod1;
    logic signed [15:0] prod2;
    logic signed [31:0] prod1_ext;
    logic signed [31:0] prod2_ext;
    logic signed [31:0] sum;

    // Two parallel 8x8 -> 16-bit signed multiplications
    assign prod1 = x1_i * w1_i;
    assign prod2 = x2_i * w2_i;

    // Explicit 32-bit sign extension before sum
    assign prod1_ext = $signed({{16{prod1[15]}}, prod1});
    assign prod2_ext = $signed({{16{prod2[15]}}, prod2});
    assign sum       = prod1_ext + prod2_ext;

    // Signed ReLU activation: max(0, sum)
    assign y_o = (sum < 32'sd0) ? 32'sd0 : sum;

endmodule
