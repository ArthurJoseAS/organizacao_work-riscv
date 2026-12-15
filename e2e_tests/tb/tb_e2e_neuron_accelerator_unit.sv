`timescale 1ns/1ps

module tb_e2e_neuron_accelerator_unit;
    logic        clk;
    logic        reset;
    logic        load_en;
    logic        exec_en;
    logic [31:0] op_x;
    logic [31:0] op_w;
    logic [31:0] result;

    string tier_arg;
    integer total_checks;
    integer error_count;
    integer cyc;
    logic [31:0] sim_res_a;
    logic [31:0] sim_res_b;

    NeuronAcceleratorUnit dut (
        .clk_i     (clk),
        .reset_i   (reset),
        .load_en_i (load_en),
        .exec_en_i (exec_en),
        .op_x_i    (op_x),
        .op_w_i    (op_w),
        .result_o  (result)
    );

    initial clk = 1'b0;
    always #5 clk = ~clk;

    task automatic check_result(input string label, input logic [31:0] expected);
        begin
            total_checks = total_checks + 1;
            if ($isunknown(result)) begin
                error_count = error_count + 1;
                $display("E2E_FAIL [%s] X/Z result_o=%b", label, result);
            end else if (result !== expected) begin
                error_count = error_count + 1;
                $display("MISMATCH [%s] expected 0x%08h (%0d) actual 0x%08h (%0d)",
                         label, expected, $signed(expected), result, $signed(result));
            end
        end
    endtask

    task automatic do_reset;
        begin
            @(negedge clk);
            reset   = 1'b1;
            load_en = 1'b0;
            exec_en = 1'b0;
            op_x    = 32'd0;
            op_w    = 32'd0;
            @(posedge clk);
            #1;
            check_result("reset_posedge", 32'd0);
            @(negedge clk);
            reset = 1'b0;
        end
    endtask

    task automatic do_load(input logic [31:0] vx, input logic [31:0] vw);
        begin
            @(negedge clk);
            load_en = 1'b1;
            exec_en = 1'b0;
            op_x    = vx;
            op_w    = vw;
            @(posedge clk);
            #1;
            @(negedge clk);
            load_en = 1'b0;
            op_x    = 32'd0;
            op_w    = 32'd0;
        end
    endtask

    task automatic do_exec(input string label, input logic [31:0] expected);
        begin
            @(negedge clk);
            load_en = 1'b0;
            exec_en = 1'b1;
            op_x    = 32'd0;
            op_w    = 32'd0;
            @(posedge clk);
            #1;
            check_result(label, expected);
            @(negedge clk);
            exec_en = 1'b0;
        end
    endtask

    task automatic do_idle(input integer n_cycles, input logic [31:0] vx, input logic [31:0] vw);
        integer k;
        begin
            for (k = 0; k < n_cycles; k = k + 1) begin
                @(negedge clk);
                load_en = 1'b0;
                exec_en = 1'b0;
                op_x    = vx ^ k;
                op_w    = vw ^ (k << 8);
                @(posedge clk);
                #1;
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("TIER=%s", tier_arg))
            tier_arg = "all";

        total_checks = 0;
        error_count  = 0;
        reset   = 1'b0;
        load_en = 1'b0;
        exec_en = 1'b0;
        op_x    = 32'd0;
        op_w    = 32'd0;

        do_reset();

        if (tier_arg == "1" || tier_arg == "all") begin
            // T1_FG2_01: reset -> 2 loads (4,3),(2,5) + exec -> 22
            do_load(32'd4, 32'd3);
            do_load(32'd2, 32'd5);
            do_exec("T1_FG2_01", 32'd22);

            // T1_FG2_02: (-4,3),(-2,5) -> 0 (ReLU)
            do_load(-32'sd4, 32'sd3);
            do_load(-32'sd2, 32'sd5);
            do_exec("T1_FG2_02", 32'd0);

            // T1_FG2_03: 32-bit sign-extended negatives (32'hfffffffb = -5, 32'hfffffffa = -6, 32'hfffffffe = -2)
            do_load(32'hfffffffb, 32'hfffffffa);
            do_load(32'd4,        32'hfffffffe);
            do_exec("T1_FG2_03", 32'd22);

            // T1_FG2_04: 2 consecutive neurons without reset
            do_load(32'd4,  32'd3);
            do_load(32'd2,  32'd5);
            do_exec("T1_FG2_04a", 32'd22);
            do_load(32'd7,  32'd8);
            do_load(-32'sd3, 32'd2);
            do_exec("T1_FG2_04b", 32'd50);

            // T1_FG2_05: idle cycles between load #1, load #2, and exec
            do_load(32'd4, 32'd3);
            do_idle(2, 32'h11111111, 32'h22222222);
            do_load(32'd2, 32'd5);
            do_idle(2, 32'h33333333, 32'h44444444);
            do_exec("T1_FG2_05", 32'd22);
        end

        if (tier_arg == "2" || tier_arg == "all") begin
            do_reset();

            // T2_FG2_01: upper-24-bit garbage ignored -> 32768
            do_load(32'hdeadbe80, 32'hcafeba80);
            do_load(32'h12345680, 32'h9abcde80);
            do_exec("T2_FG2_01", 32'h00008000);

            // T2_FG2_02: 10-cycle idle retention while toggling op_x / op_w
            do_load(32'd10, 32'd4);
            do_load(32'd3,  32'd2);
            do_exec("T2_FG2_02_init", 32'd46);
            for (cyc = 0; cyc < 10; cyc = cyc + 1) begin
                do_idle(1, 32'h7f7f7f7f, 32'hffffffff);
                check_result("T2_FG2_02_idle", 32'd46);
            end

            // T2_FG2_03: opaque-box load_idx reset + pair-1 preservation proof
            do_load(32'd4, 32'd3);
            do_load(32'd2, 32'd5);
            do_exec("T2_FG2_03_base", 32'd22);
            // Partial load (sets load_idx = 1)
            do_load(32'd10, 32'd10);
            // exec resets load_idx back to 0 while keeping pair 1 = (2, 5)
            do_exec("T2_FG2_03_mid", 32'd110);
            // Single load must overwrite pair 0 -> (1, 1) + (2, 5) = 11 (NOT 101)
            do_load(32'd1, 32'd1);
            do_exec("T2_FG2_03_proof", 32'd11);

            // T2_FG2_04: reset mid-load (when load_idx == 1)
            do_load(32'd9, 32'd9);
            do_reset();
            // After reset, load_idx == 0 and pair 1 == (0, 0), so single load (2,3) -> 6
            do_load(32'd2, 32'd3);
            do_exec("T2_FG2_04", 32'd6);

            // T2_FG2_05: simultaneous load_en_i & exec_en_i X/Z-free determinism
            do_reset();
            do_load(32'd4, 32'd3);
            do_load(32'd2, 32'd5);
            do_exec("T2_FG2_05_pre", 32'd22);
            @(negedge clk);
            load_en = 1'b1;
            exec_en = 1'b1;
            op_x    = 32'd10;
            op_w    = 32'd5;
            @(posedge clk);
            #1;
            sim_res_a = result;
            total_checks = total_checks + 1;
            if ($isunknown(sim_res_a)) begin
                error_count = error_count + 1;
                $display("E2E_FAIL [T2_FG2_05_sim] X/Z result_o=%b", sim_res_a);
            end
            @(negedge clk);
            load_en = 1'b0;
            exec_en = 1'b0;
            op_x    = 32'd0;
            op_w    = 32'd0;
            do_load(32'd1, 32'd1);
            @(negedge clk);
            exec_en = 1'b1;
            @(posedge clk);
            #1;
            sim_res_b = result;
            total_checks = total_checks + 1;
            if ($isunknown(sim_res_b)) begin
                error_count = error_count + 1;
                $display("E2E_FAIL [T2_FG2_05_post] X/Z result_o=%b", sim_res_b);
            end else if (sim_res_b !== 32'd51 && sim_res_b !== 32'd11) begin
                error_count = error_count + 1;
                $display("E2E_FAIL [T2_FG2_05_post] unexpected non-deterministic result 0x%08h", sim_res_b);
            end
            @(negedge clk);
            exec_en = 1'b0;
        end

        if (tier_arg != "1" && tier_arg != "2" && tier_arg != "all") begin
            error_count = error_count + 1;
            $display("E2E_FAIL tier=%s module=NeuronAcceleratorUnit invalid +TIER argument", tier_arg);
        end
        if (total_checks == 0) begin
            error_count = error_count + 1;
            $display("E2E_FAIL tier=%s module=NeuronAcceleratorUnit zero checks executed", tier_arg);
        end

        if (error_count == 0 && total_checks > 0) begin
            $display("E2E_PASS tier=%s module=NeuronAcceleratorUnit checks=%0d errors=0",
                     tier_arg, total_checks);
            $finish(0);
        end else begin
            $display("E2E_FAIL tier=%s module=NeuronAcceleratorUnit checks=%0d errors=%0d",
                     tier_arg, total_checks, error_count);
            $finish(1);
        end
    end
endmodule
