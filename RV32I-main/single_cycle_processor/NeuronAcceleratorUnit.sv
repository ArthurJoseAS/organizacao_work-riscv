/***************************************************************************
* Copyright (c) 2026 Arthur Skeete e Vinicius de Lima
* SPDX-License-Identifier: GPL-3.0-only
*
* Module: NeuronAcceleratorUnit.sv
*
* Description:
*
* Sequential wrapper around combinational NeuronAccelerator for RV32I
* single-cycle processor integration (Etapa 2). Stores two signed 8-bit
* (input, weight) operand pairs across sequential acc_load cycles and
* exposes the combinational ReLU dot-product result for acc_exec.
***************************************************************************/

module NeuronAcceleratorUnit
(
    input  logic        clk_i,
    input  logic        reset_i,
    input  logic        load_en_i,
    input  logic        exec_en_i,
    input  logic [31:0] op_x_i,
    input  logic [31:0] op_w_i,
    output logic [31:0] result_o
);

    logic signed [7:0]  x1_reg;
    logic signed [7:0]  w1_reg;
    logic signed [7:0]  x2_reg;
    logic signed [7:0]  w2_reg;
    logic               load_idx;
    logic signed [31:0] acc_y;

    always_ff @(posedge clk_i or posedge reset_i)
    begin
        if (reset_i)
        begin
            x1_reg   <= 8'sd0;
            w1_reg   <= 8'sd0;
            x2_reg   <= 8'sd0;
            w2_reg   <= 8'sd0;
            load_idx <= 1'b0;
        end
        else if (load_en_i)
        begin
            if (load_idx == 1'b0)
            begin
                x1_reg <= signed'(op_x_i[7:0]);
                w1_reg <= signed'(op_w_i[7:0]);
            end
            else
            begin
                x2_reg <= signed'(op_x_i[7:0]);
                w2_reg <= signed'(op_w_i[7:0]);
            end
            load_idx <= ~load_idx;
        end
        else if (exec_en_i)
        begin
            load_idx <= 1'b0;
        end
    end

    NeuronAccelerator u_neuron_acc
    (
        .x1_i (x1_reg),
        .w1_i (w1_reg),
        .x2_i (x2_reg),
        .w2_i (w2_reg),
        .y_o  (acc_y)
    );

    assign result_o = acc_y;

endmodule
