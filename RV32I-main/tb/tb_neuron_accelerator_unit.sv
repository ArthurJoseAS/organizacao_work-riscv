`timescale 1ns/1ps

/***************************************************************************
* Copyright (c) 2026 Arthur Skeete e Vinicius de Lima
* SPDX-License-Identifier: GPL-3.0-only
*
* Module: tb_neuron_accelerator_unit.sv
*
* Description:
*
* Self-checking directed unit testbench for sequential NeuronAcceleratorUnit
* (Etapa 2 wrapper), verifying G1-G9: async/sync reset, 2-cycle load + exec
* with 32-bit sign-extended negatives and ReLU clamping, upper-24-bit
* truncation, multi-cycle idle retention, consecutive neurons (+32768),
* partial-load + exec_en_i load_idx reset, mid-operation reset, and
* load_en_i > exec_en_i priority, with optional +WAVE=<vcd> capture.
***************************************************************************/

module tb_neuron_accelerator_unit;

    logic        clk_i;
    logic        reset_i;
    logic        load_en_i;
    logic        exec_en_i;
    logic [31:0] op_x_i;
    logic [31:0] op_w_i;
    logic [31:0] result_o;

    integer      pass_count;
    integer      error_count;
    logic        wave_enabled;
    string       wave_file_name;

    NeuronAcceleratorUnit dut
    (
        .clk_i     (clk_i),
        .reset_i   (reset_i),
        .load_en_i (load_en_i),
        .exec_en_i (exec_en_i),
        .op_x_i    (op_x_i),
        .op_w_i    (op_w_i),
        .result_o  (result_o)
    );

    initial
    begin
        clk_i = 1'b0;
        forever #5 clk_i = ~clk_i;
    end

    task automatic check_result
    (
        input string              label,
        input logic signed [31:0] expected
    );
        logic signed [31:0] actual_signed;
        begin
            actual_signed = $signed(result_o);
            if (actual_signed !== expected)
            begin
                error_count = error_count + 1;
                $display("[FAIL] %s: expected=%0d actual=%0d",
                         label, expected, actual_signed);
            end
            else
            begin
                pass_count = pass_count + 1;
                $display("[PASS] %s: result_o=%0d",
                         label, actual_signed);
            end
        end
    endtask

    task automatic step_cycle
    (
        input logic               rst,
        input logic               ld,
        input logic               ex,
        input logic [31:0]        vx,
        input logic [31:0]        vw,
        input string              label,
        input logic signed [31:0] expected
    );
        begin
            @(negedge clk_i);
            reset_i   = rst;
            load_en_i = ld;
            exec_en_i = ex;
            op_x_i    = vx;
            op_w_i    = vw;
            @(posedge clk_i);
            #1;
            check_result(label, expected);
        end
    endtask

    task automatic run_neuron
    (
        input string              label,
        input logic [31:0]        x1,
        input logic [31:0]        w1,
        input logic [31:0]        x2,
        input logic [31:0]        w2,
        input logic signed [31:0] expected_load0,
        input logic signed [31:0] expected_load1,
        input logic signed [31:0] expected_exec
    );
        begin
            step_cycle(1'b0, 1'b1, 1'b0, x1, w1, {label, "_load0"}, expected_load0);
            step_cycle(1'b0, 1'b1, 1'b0, x2, w2, {label, "_load1"}, expected_load1);
            step_cycle(1'b0, 1'b0, 1'b1, 32'd0, 32'd0, {label, "_exec"}, expected_exec);
        end
    endtask

    initial
    begin
        wave_enabled = 1'b0;
        if ($value$plusargs("WAVE=%s", wave_file_name))
        begin
            wave_enabled = 1'b1;
            $dumpfile(wave_file_name);
            $dumpvars(0);
        end

        pass_count  = 0;
        error_count = 0;

        // G1: Power-on async + sync reset
        reset_i   = 1'b1;
        load_en_i = 1'b0;
        exec_en_i = 1'b0;
        op_x_i    = 32'h00000005;
        op_w_i    = 32'h00000005;
        #1;
        check_result("G1_async_reset_t1", 32'sd0);
        @(posedge clk_i);
        #1;
        check_result("G1_sync_reset_edge1", 32'sd0);
        @(posedge clk_i);
        #1;
        check_result("G1_sync_reset_edge2", 32'sd0);
        step_cycle(1'b0, 1'b0, 1'b0, 32'd0, 32'd0, "G1_post_reset_idle", 32'sd0);

        // G2: 2-cycle load + exec (positive outcome w/ 32b sign-ext negatives)
        run_neuron("G2",
                   32'hfffffffa, 32'hfffffffb,
                   32'd4,        32'hfffffffe,
                   32'sd30, 32'sd22, 32'sd22);

        // G3: 2-cycle load + exec (ReLU clamp w/ 32'hfffffffb -> -5)
        run_neuron("G3",
                   32'd5, 32'hfffffffb,
                   32'd3, 32'd2,
                   32'sd0, 32'sd0, 32'sd0);

        // G4: Upper-24-bit truncation ([7:0] slice only)
        run_neuron("G4",
                   32'h123456fb, 32'hdeadbe04,
                   32'hffffff07, 32'h00cafe05,
                   32'sd0, 32'sd15, 32'sd15);

        // G5: Multi-cycle idle retention with changing operand buses
        step_cycle(1'b0, 1'b0, 1'b0, 32'h7f7f7f7f, 32'h80808080, "G5_idle1", 32'sd15);
        step_cycle(1'b0, 1'b0, 1'b0, 32'h11111111, 32'h22222222, "G5_idle2", 32'sd15);
        step_cycle(1'b0, 1'b0, 1'b0, 32'hffffffff, 32'h00000000, "G5_idle3", 32'sd15);
        step_cycle(1'b0, 1'b0, 1'b0, 32'h0000000a, 32'h0000000a, "G5_idle4", 32'sd15);
        step_cycle(1'b0, 1'b0, 1'b1, 32'h0000000a, 32'h0000000a, "G5_exec",  32'sd15);

        // G6: 2 consecutive neurons + max +32768 case (no reset between neurons)
        run_neuron("G6_neuronA",
                   32'd4, 32'd3,
                   32'd2, 32'd5,
                   32'sd47, 32'sd22, 32'sd22);
        run_neuron("G6_neuronB",
                   32'hffffff80, 32'hffffff80,
                   32'hffffff80, 32'hffffff80,
                   32'sd16394, 32'sd32768, 32'sd32768);

        // G7: Partial-load + exec_en_i resets load_idx while preserving operands
        run_neuron("G7_setup",
                   32'd2, 32'd3,
                   32'd4, 32'd5,
                   32'sd16390, 32'sd26, 32'sd26);
        step_cycle(1'b0, 1'b1, 1'b0, 32'd10, 32'd10, "G7_partial_load0", 32'sd120);
        step_cycle(1'b0, 1'b0, 1'b1, 32'd0,  32'd0,  "G7_exec_reset_idx", 32'sd120);
        step_cycle(1'b0, 1'b1, 1'b0, 32'hffffffff, 32'd1, "G7_load_after_exec", 32'sd19);
        step_cycle(1'b0, 1'b0, 1'b1, 32'd0, 32'd0, "G7_cleanup_exec", 32'sd19);

        // G8: Mid-operation async/sync reset clearing registers & load_idx
        step_cycle(1'b0, 1'b1, 1'b0, 32'd10, 32'd10, "G8_partial_load0", 32'sd120);
        @(negedge clk_i);
        #1;
        reset_i   = 1'b1;
        load_en_i = 1'b0;
        exec_en_i = 1'b0;
        #1;
        check_result("G8_midop_async_reset", 32'sd0);
        @(posedge clk_i);
        #1;
        check_result("G8_midop_sync_reset", 32'sd0);
        step_cycle(1'b0, 1'b0, 1'b0, 32'd0, 32'd0, "G8_post_reset_idle", 32'sd0);
        run_neuron("G8_verify_idx_setup",
                   32'd2, 32'd3,
                   32'd4, 32'd5,
                   32'sd6, 32'sd26, 32'sd26);
        step_cycle(1'b0, 1'b1, 1'b0, 32'd10, 32'd10, "G8_verify_idx_loadC", 32'sd120);
        step_cycle(1'b0, 1'b0, 1'b1, 32'd0,  32'd0,  "G8_cleanup_exec",     32'sd120);

        // G9: Deterministic load_en_i > exec_en_i priority in load_idx=0 and load_idx=1
        run_neuron("G9_setup",
                   32'd2, 32'd3,
                   32'd4, 32'd5,
                   32'sd26, 32'sd26, 32'sd26);
        // Subtest 9a (load_idx = 0)
        step_cycle(1'b0, 1'b1, 1'b1, 32'd10, 32'd10, "G9a_both_hi_idx0",    32'sd120);
        step_cycle(1'b0, 1'b1, 1'b0, 32'd1,  32'd1,  "G9a_next_load_idx1",  32'sd101);
        // Subtest 9b (load_idx = 1)
        step_cycle(1'b0, 1'b1, 1'b0, 32'd2,  32'd3,  "G9b_prep_load0",      32'sd7);
        step_cycle(1'b0, 1'b1, 1'b1, 32'd7,  32'd8,  "G9b_both_hi_idx1",    32'sd62);
        step_cycle(1'b0, 1'b1, 1'b0, 32'd1,  32'd1,  "G9b_next_load_idx0",  32'sd57);
        step_cycle(1'b0, 1'b0, 1'b1, 32'd0,  32'd0,  "G9_cleanup_exec",     32'sd57);

        if (error_count == 0)
        begin
            $display("PASS (%0d/%0d)", pass_count, pass_count);
            $display("Errors: 0");
            if (wave_enabled)
                $dumpflush;
            #1;
            $finish(0);
        end
        else
        begin
            $display("FAIL (%0d/%0d)", pass_count, pass_count + error_count);
            $display("Errors: %0d", error_count);
            if (wave_enabled)
                $dumpflush;
            #1;
            $fatal(1, "tb_neuron_accelerator_unit failed with %0d error(s)", error_count);
        end
    end

endmodule
