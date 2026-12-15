`timescale 1ns/1ps

/***************************************************************************
* Copyright (c) 2026 Arthur Skeete e Vinicius de Lima
* SPDX-License-Identifier: GPL-3.0-only
*
* Module: tb_neuron_accelerator.sv
*
* Description:
*
* Self-checking directed unit testbench for combinational NeuronAccelerator
* (Etapa 1), verifying 10 mandatory signed input/weight vectors, ReLU
* clamping, 32-bit overflow prevention (+32768), and optional VCD capture.
***************************************************************************/

module tb_neuron_accelerator;

    logic signed [7:0]  x1;
    logic signed [7:0]  w1;
    logic signed [7:0]  x2;
    logic signed [7:0]  w2;
    logic signed [31:0] y;

    integer             pass_count;
    integer             error_count;
    logic               wave_enabled;
    string              wave_file_name;

    NeuronAccelerator dut
    (
        .x1_i (x1),
        .w1_i (w1),
        .x2_i (x2),
        .w2_i (w2),
        .y_o  (y)
    );

    task automatic check_case
    (
        input integer             case_id,
        input logic signed [7:0]  vx1,
        input logic signed [7:0]  vw1,
        input logic signed [7:0]  vx2,
        input logic signed [7:0]  vw2,
        input logic signed [31:0] expected_y
    );
        begin
            x1 = vx1;
            w1 = vw1;
            x2 = vx2;
            w2 = vw2;
            #5;
            if (y !== expected_y)
            begin
                error_count = error_count + 1;
                $display("[FAIL] Case %0d: x1=%0d w1=%0d x2=%0d w2=%0d | expected=%0d actual=%0d",
                         case_id, vx1, vw1, vx2, vw2, expected_y, y);
            end
            else
            begin
                pass_count = pass_count + 1;
                $display("[PASS] Case %0d: x1=%0d w1=%0d x2=%0d w2=%0d -> y=%0d",
                         case_id, vx1, vw1, vx2, vw2, y);
            end
            #5;
        end
    endtask

    initial
    begin
        wave_enabled = 1'b0;
        if ($value$plusargs("WAVE=%s", wave_file_name))
        begin
            wave_enabled = 1'b1;
            $dumpfile(wave_file_name);
            $dumpvars(0, tb_neuron_accelerator);
        end

        x1          = 8'sd0;
        w1          = 8'sd0;
        x2          = 8'sd0;
        w2          = 8'sd0;
        pass_count  = 0;
        error_count = 0;
        #1;

        check_case( 1,  8'sd4,   8'sd3,    8'sd2,   8'sd5,   32'sd22);
        check_case( 2, -8'sd4,   8'sd3,   -8'sd2,   8'sd5,   32'sd0);
        check_case( 3,  8'sd5,  -8'sd4,    8'sd3,   8'sd2,   32'sd0);
        check_case( 4, -8'sd6,  -8'sd5,    8'sd4,  -8'sd2,   32'sd22);
        check_case( 5,  8'sd10,  8'sd5,  -8'sd10,   8'sd5,   32'sd0);
        check_case( 6,  8'sd0,   8'sd0,    8'sd0,   8'sd0,   32'sd0);
        check_case( 7,  8'sh80,  8'sd0,    8'sd127, 8'sd0,   32'sd0);
        check_case( 8,  8'sh80,  8'sh80,   8'sh80,  8'sh80,  32'sd32768);
        check_case( 9,  8'sd127, 8'sd127,  8'sd127, 8'sd127, 32'sd32258);
        check_case(10,  8'sh80,  8'sd127,  8'sh80,  8'sd127, 32'sd0);

        if (error_count == 0)
        begin
            $display("PASS (%0d/10)", pass_count);
            $display("Errors: 0");
            if (wave_enabled)
                $dumpflush;
            #1;
            $finish(0);
        end
        else
        begin
            $display("FAIL (%0d/10)", pass_count);
            $display("Errors: %0d", error_count);
            if (wave_enabled)
                $dumpflush;
            #1;
            $fatal(1, "tb_neuron_accelerator failed with %0d error(s)", error_count);
        end
    end

endmodule
