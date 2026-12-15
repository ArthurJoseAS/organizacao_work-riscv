addi x1, x0, 4
            addi x2, x0, 3
            addi x3, x0, 2
            addi x4, x0, 5
            addi x10, x0, 55
            acc_load x1, x2
            .insn r 0b0001011, 1, 0, x10, x1, x2
            .insn r 0b0001011, 6, 0, x10, x3, x4
            .insn r 0b0001011, 7, 0, x10, x3, x4
            acc_load x3, x4
            acc_exec x11
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
