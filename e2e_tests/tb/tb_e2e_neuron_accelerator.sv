`timescale 1ns/1ps

module tb_e2e_neuron_accelerator;
    logic signed [7:0]  x1, w1, x2, w2;
    logic signed [31:0] y;

    string tier_arg;
    integer total_vectors;
    integer error_count;
    integer seed_state;
    integer idx;
    logic [31:0] rand_word;

    NeuronAccelerator dut (
        .x1_i (x1),
        .w1_i (w1),
        .x2_i (x2),
        .w2_i (w2),
        .y_o  (y)
    );

    function automatic logic signed [31:0] calc_expected(
        input logic signed [7:0] a,
        input logic signed [7:0] b,
        input logic signed [7:0] c,
        input logic signed [7:0] d
    );
        int p1;
        int p2;
        int sum;
        begin
            p1  = int'(a) * int'(b);
            p2  = int'(c) * int'(d);
            sum = p1 + p2;
            if (sum < 0)
                calc_expected = 32'sd0;
            else
                calc_expected = sum;
        end
    endfunction

    task automatic check_vec(
        input string label,
        input logic signed [7:0] vx1,
        input logic signed [7:0] vw1,
        input logic signed [7:0] vx2,
        input logic signed [7:0] vw2
    );
        logic signed [31:0] exp_y;
        begin
            x1 = vx1;
            w1 = vw1;
            x2 = vx2;
            w2 = vw2;
            #1;
            exp_y = calc_expected(vx1, vw1, vx2, vw2);
            total_vectors = total_vectors + 1;
            if ($isunknown(y)) begin
                error_count = error_count + 1;
                $display("E2E_FAIL [%s] x/z output y_o=%b for (%0d,%0d,%0d,%0d)",
                         label, y, vx1, vw1, vx2, vw2);
            end else if (y !== exp_y) begin
                error_count = error_count + 1;
                $display("MISMATCH [%s] (%0d,%0d,%0d,%0d): expected %0d (0x%08h) actual %0d (0x%08h)",
                         label, vx1, vw1, vx2, vw2, exp_y, exp_y, y, y);
            end
        end
    endtask

    function automatic logic [31:0] next_rng(input logic [31:0] s);
        begin
            next_rng = (s * 32'd1664525) + 32'd1013904223;
        end
    endfunction

    initial begin
        if (!$value$plusargs("TIER=%s", tier_arg))
            tier_arg = "all";

        total_vectors = 0;
        error_count = 0;
        x1 = 8'sd0;
        w1 = 8'sd0;
        x2 = 8'sd0;
        w2 = 8'sd0;
        #1;

        if (tier_arg == "1" || tier_arg == "all") begin
            // T1_FG1_01..05 isolated happy-path vectors
            check_vec("T1_FG1_01",  8'sd4,   8'sd3,   8'sd2,   8'sd5);
            check_vec("T1_FG1_02", -8'sd6,  -8'sd5,   8'sd4,  -8'sd2);
            check_vec("T1_FG1_03",  8'sd5,  -8'sd4,   8'sd3,   8'sd2);
            check_vec("T1_FG1_04", -8'sd4,   8'sd3,  -8'sd2,   8'sd5);
            check_vec("T1_FG1_05",  8'sd12,  8'sd10,  8'sd7,   8'sd8);

            // 10 mandatory vectors from Acceptance Criteria
            check_vec("MAND_01",  8'sd4,    8'sd3,    8'sd2,    8'sd5);
            check_vec("MAND_02", -8'sd4,    8'sd3,   -8'sd2,    8'sd5);
            check_vec("MAND_03",  8'sd5,   -8'sd4,    8'sd3,    8'sd2);
            check_vec("MAND_04", -8'sd6,   -8'sd5,    8'sd4,   -8'sd2);
            check_vec("MAND_05",  8'sd10,   8'sd5,   -8'sd10,   8'sd5);
            check_vec("MAND_06",  8'sd0,    8'sd0,    8'sd0,    8'sd0);
            check_vec("MAND_07", -8'sd128,  8'sd0,    8'sd127,  8'sd0);
            check_vec("MAND_08", -8'sd128, -8'sd128, -8'sd128, -8'sd128);
            check_vec("MAND_09",  8'sd127,  8'sd127,  8'sd127,  8'sd127);
            check_vec("MAND_10", -8'sd128,  8'sd127, -8'sd128,  8'sd127);

            // 2,048 seeded deterministic vectors covering [-128, 127]
            seed_state = 32'h13572468;
            for (idx = 0; idx < 2048; idx = idx + 1) begin
                seed_state = next_rng(seed_state);
                rand_word = seed_state;
                check_vec("RAND_2048",
                          $signed(rand_word[7:0]),
                          $signed(rand_word[15:8]),
                          $signed(rand_word[23:16]),
                          $signed(rand_word[31:24]));
            end
        end

        if (tier_arg == "2" || tier_arg == "all") begin
            // T2_FG1_01: +32768 anti-overflow
            check_vec("T2_FG1_01", -8'sd128, -8'sd128, -8'sd128, -8'sd128);
            // T2_FG1_02: max +127
            check_vec("T2_FG1_02",  8'sd127,  8'sd127,  8'sd127,  8'sd127);
            // T2_FG1_03: -32512 ReLU clamp
            check_vec("T2_FG1_03", -8'sd128,  8'sd127, -8'sd128,  8'sd127);
            // T2_FG1_04: exact zero cancellations
            check_vec("T2_FG1_04a",  8'sd10,  8'sd5,  -8'sd10,  8'sd5);
            check_vec("T2_FG1_04b", -8'sd128, 8'sd0,   8'sd127, 8'sd0);
            check_vec("T2_FG1_04c",  8'sd0,   8'sd0,   8'sd0,   8'sd0);
            // T2_FG1_05: ReLU -1 vs +1 boundary
            check_vec("T2_FG1_05a", -8'sd128,  8'sd1,  8'sd127, 8'sd1);
            check_vec("T2_FG1_05b",  8'sd127,  8'sd1, -8'sd126, 8'sd1);
            check_vec("T2_FG1_05c",  8'sd1,   -8'sd1,  8'sd0,   8'sd0);
            // T2_FG1_06: asymmetric near-32k
            check_vec("T2_FG1_06a", -8'sd128, -8'sd128,  8'sd127,  8'sd127);
            check_vec("T2_FG1_06b", -8'sd128, -8'sd128, -8'sd128, -8'sd127);
        end

        if (tier_arg != "1" && tier_arg != "2" && tier_arg != "all") begin
            error_count = error_count + 1;
            $display("E2E_FAIL tier=%s module=NeuronAccelerator invalid +TIER argument", tier_arg);
        end
        if (total_vectors == 0) begin
            error_count = error_count + 1;
            $display("E2E_FAIL tier=%s module=NeuronAccelerator zero vectors executed", tier_arg);
        end

        if (error_count == 0 && total_vectors > 0) begin
            $display("E2E_PASS tier=%s module=NeuronAccelerator vectors=%0d errors=0",
                     tier_arg, total_vectors);
            $finish(0);
        end else begin
            $display("E2E_FAIL tier=%s module=NeuronAccelerator vectors=%0d errors=%0d",
                     tier_arg, total_vectors, error_count);
            $finish(1);
        end
    end
endmodule
