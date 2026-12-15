`timescale 1ns/1ps

import risc_v_32_i_pkg::*;

module tb_e2e_core (
    output logic [31:0] write_data, data_address,
    output logic        write_enable
);
    logic        clk;
    logic        reset;
    logic [31:0] instruction_address;
    logic [31:0] instruction_data;
    logic [31:0] read_data;
    logic [3:0]  write_data_strobe;

    integer cycle_count;
    integer mismatch_count;
    integer completion_cycle;
    integer max_cycles;
    integer instruction_count_target;
    integer retire_count;

    logic completion_detected;
    logic expectations_loaded;

    logic [31:0] expected_registers [0:31];
    logic [31:0] expected_memory    [0:63];
    logic        expected_register_valid [0:31];
    logic        expected_memory_valid   [0:63];
    logic [31:0] expected_completion_address;
    logic [31:0] expected_completion_write_data;
    logic        expected_completion_valid;

    integer expected_file;
    integer parse_status;
    integer expected_index;
    logic [31:0] expected_value;

    string record_type;
    string tier_name;
    string test_name;
    string expected_file_name;
    string state_file_name;
    string termination_mode;
    string wave_file_name;
    logic  state_output_enabled;
    logic  expected_path_given;

    logic        retire_valid;
    logic [31:0] retire_pc;
    logic [31:0] retire_instruction;
    logic        retire_reg_write;
    logic [4:0]  retire_rd;
    logic [31:0] retire_rd_value;

    always #5 clk = ~clk;

    task automatic check_value(
        input string       name,
        input logic [31:0] expected,
        input logic [31:0] actual
    );
        begin
            if (actual !== expected) begin
                mismatch_count = mismatch_count + 1;
                $display("MISMATCH: %s expected %h actual %h", name, expected, actual);
            end
        end
    endtask

    task automatic write_state_file;
        integer state_file;
        integer state_index;
        begin
            if (state_output_enabled) begin
                state_file = $fopen(state_file_name, "w");
                if (state_file == 0) begin
                    $display("E2E_FAIL tier=%s test=%s unable to open state output %s",
                             tier_name, test_name, state_file_name);
                    mismatch_count = mismatch_count + 1;
                end else begin
                    $fwrite(state_file, "PC_IF %h\n", PrCore.PC_if);
                    $fwrite(state_file, "COMPLETION 1\n");
                    $fwrite(state_file, "REG 0 %h\n", PrCore.regfile.register[0]);
                    for (state_index = 1; state_index < 32; state_index = state_index + 1)
                        $fwrite(state_file, "REG %0d %h\n", state_index, PrCore.regfile.register[state_index]);
                    for (state_index = 0; state_index < 64; state_index = state_index + 1)
                        $fwrite(state_file, "MEM %0d %h\n", state_index, dmem.data[state_index]);
                    $fclose(state_file);
                end
            end
        end
    endtask

    initial begin
        if ($value$plusargs("WAVE=%s", wave_file_name)) begin
            $dumpfile(wave_file_name);
            $dumpvars(0, tb_e2e_core);
        end
    end

    initial begin
        expectations_loaded       = 1'b0;
        expected_completion_valid = 1'b0;

        if (!$value$plusargs("TIER=%s", tier_name))
            tier_name = "0";
        if (!$value$plusargs("TEST=%s", test_name))
            test_name = "e2e_core";
        if (!$value$plusargs("TERMINATION=%s", termination_mode))
            termination_mode = "completion_store";

        instruction_count_target = 0;
        void'($value$plusargs("INSTRUCTION_COUNT=%d", instruction_count_target));

        max_cycles = 500;
        void'($value$plusargs("MAX_CYCLES=%d", max_cycles));

        expected_path_given = $value$plusargs("EXPECTED=%s", expected_file_name);
        if (!expected_path_given)
            expected_file_name = {"expected/", test_name, "_expected.txt"};

        state_output_enabled = $value$plusargs("STATE_OUT=%s", state_file_name);

        for (expected_index = 0; expected_index < 32; expected_index = expected_index + 1)
            expected_register_valid[expected_index] = 1'b0;
        for (expected_index = 0; expected_index < 64; expected_index = expected_index + 1)
            expected_memory_valid[expected_index] = 1'b0;

        if (expected_path_given || termination_mode == "completion_store") begin
            expected_file = $fopen(expected_file_name, "r");
            if (expected_file == 0 && termination_mode == "completion_store") begin
                $display("E2E_FAIL tier=%s test=%s unable to open expected file %s",
                         tier_name, test_name, expected_file_name);
                $finish(1);
            end
        end else begin
            expected_file = 0;
        end

        while (expected_file != 0 && !$feof(expected_file)) begin
            record_type = "";
            parse_status = $fscanf(expected_file, "%s %d %h\n",
                                   record_type, expected_index, expected_value);
            if (parse_status == 3) begin
                if (record_type == "REGISTER") begin
                    expected_registers[expected_index]      = expected_value;
                    expected_register_valid[expected_index] = 1'b1;
                end else if (record_type == "MEMORY") begin
                    expected_memory[expected_index]      = expected_value;
                    expected_memory_valid[expected_index] = 1'b1;
                end else if (record_type == "COMPLETE") begin
                    expected_completion_address    = expected_index;
                    expected_completion_write_data = expected_value;
                    expected_completion_valid      = 1'b1;
                end
            end
        end
        if (expected_file != 0)
            $fclose(expected_file);

        expectations_loaded = 1'b1;
    end

    initial begin
        wait (expectations_loaded);
        clk                 = 1'b0;
        reset               = 1'b1;
        cycle_count         = 0;
        mismatch_count      = 0;
        completion_cycle    = 0;
        completion_detected = 1'b0;
        retire_count        = 0;

        repeat (2) @(posedge clk);
        reset = 1'b0;

        while (!completion_detected && cycle_count < max_cycles) begin
            @(negedge clk);
            cycle_count = cycle_count + 1;

            if (PrCore.regfile.register[0] !== 32'h00000000) begin
                mismatch_count = mismatch_count + 1;
                $display("MISMATCH: x0 mutated to %h at cycle %0d",
                         PrCore.regfile.register[0], cycle_count);
            end
            if (retire_valid && retire_reg_write && (retire_rd == 5'd0)) begin
                mismatch_count = mismatch_count + 1;
                $display("MISMATCH: retire_reg_write asserted for rd=x0 at cycle %0d", cycle_count);
            end
            if ($isunknown(write_enable) || (write_enable && ($isunknown(data_address) || $isunknown(write_data)))) begin
                mismatch_count = mismatch_count + 1;
                $display("MISMATCH: X/Z store at cycle %0d we=%b addr=%b data=%b",
                         cycle_count, write_enable, data_address, write_data);
            end

            if (termination_mode == "instruction_count" && retire_valid) begin
                retire_count = retire_count + 1;
                if (retire_count >= instruction_count_target) begin
                    completion_detected = 1'b1;
                    completion_cycle    = cycle_count;
                end
            end else if (termination_mode == "completion_store" &&
                         write_enable && expected_completion_valid &&
                         (data_address === expected_completion_address) &&
                         (write_data === expected_completion_write_data)) begin
                completion_detected = 1'b1;
                completion_cycle    = cycle_count;
            end
        end

        if (!completion_detected) begin
            $display("E2E_FAIL tier=%s test=%s timeout after %0d cycles",
                     tier_name, test_name, cycle_count);
            $finish(1);
        end

        @(posedge clk);
        #1;

        check_value("x0_invariant", 32'h00000000, PrCore.regfile.register[0]);

        for (expected_index = 0; expected_index < 32; expected_index = expected_index + 1) begin
            if (expected_register_valid[expected_index]) begin
                check_value($sformatf("x%0d", expected_index),
                            expected_registers[expected_index],
                            PrCore.regfile.register[expected_index]);
            end
        end

        for (expected_index = 0; expected_index < 64; expected_index = expected_index + 1) begin
            if (expected_memory_valid[expected_index]) begin
                check_value($sformatf("data[%0d]", expected_index),
                            expected_memory[expected_index],
                            dmem.data[expected_index]);
            end
        end

        write_state_file();

        if (mismatch_count == 0) begin
            $display("E2E_PASS tier=%s test=%s cycles=%0d errors=0",
                     tier_name, test_name, completion_cycle);
            $finish(0);
        end else begin
            $display("E2E_FAIL tier=%s test=%s cycles=%0d errors=%0d",
                     tier_name, test_name, completion_cycle, mismatch_count);
            $finish(1);
        end
    end

    InstructionMemory imem (
        .instruction_data_o    (instruction_data),
        .instruction_address_i (instruction_address)
    );

    ProcessorCore PrCore (
        .clk_i                 (clk),
        .reset_i               (reset),
        .instruction_address_o (instruction_address),
        .instruction_data_i    (instruction_data),
        .read_data_i           (read_data),
        .write_enable_o        (write_enable),
        .write_data_o          (write_data),
        .write_data_strobe_o   (write_data_strobe),
        .address_o             (data_address),
        .retire_valid_o        (retire_valid),
        .retire_pc_o           (retire_pc),
        .retire_instruction_o  (retire_instruction),
        .retire_reg_write_o    (retire_reg_write),
        .retire_rd_o           (retire_rd),
        .retire_rd_value_o     (retire_rd_value)
    );

    DataMemory dmem (
        .read_data_o    (read_data),
        .clk_i          (clk),
        .write_enable_i (write_enable),
        .write_data_i   (write_data),
        .address_i      (data_address)
    );

endmodule
