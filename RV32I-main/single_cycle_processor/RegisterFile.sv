/***************************************************************************
* Copyright (c) 2022 Hariesh Anbalagan
* SPDX-License-Identifier: GPL-3.0-only
* 
* Module: RegisterFile.sv
*
* Description:
*
* This holds the architectural register file, which contains the registers
* associated with processor to store data
*
* A third read port was added: the MAC instruction uses rd as accumulator,
* so the current value of rd must be read in the same cycle.
***************************************************************************/

module RegisterFile #(parameter XLEN = 32, parameter REG_ADDR_WIDTH = 5)
(
    output logic [XLEN-1:0]             read_data_1_o,
    output logic [XLEN-1:0]             read_data_2_o,
    output logic [XLEN-1:0]             read_data_3_o,
    input  logic                        clk_i,
    input  logic                        write_enable_i,
    input  logic [XLEN-1:0]             write_data_i,
    input  logic [REG_ADDR_WIDTH-1:0]   write_address_i,
    input  logic [REG_ADDR_WIDTH-1:0]   read_address_1_i,
    input  logic [REG_ADDR_WIDTH-1:0]   read_address_2_i,
    input  logic [REG_ADDR_WIDTH-1:0]   read_address_3_i
);

    logic [XLEN-1:0]register [XLEN-1:0];

    // x0 nunca e escrito, entao basta inicializar uma vez.
    initial
    begin
        register[0] = {XLEN{1'b0}};
    end

    assign read_data_1_o = (read_address_1_i == {REG_ADDR_WIDTH{1'b0}}) ? {XLEN{1'b0}} : register[read_address_1_i];
    assign read_data_2_o = (read_address_2_i == {REG_ADDR_WIDTH{1'b0}}) ? {XLEN{1'b0}} : register[read_address_2_i];
    assign read_data_3_o = (read_address_3_i == {REG_ADDR_WIDTH{1'b0}}) ? {XLEN{1'b0}} : register[read_address_3_i];

    always_ff @(negedge clk_i)
    begin
        if (write_enable_i == 1 && write_address_i != 0)
        begin
            register[write_address_i] <= write_data_i;
        end
    end

endmodule
