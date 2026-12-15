lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            addi x5, x0, 1
            addi x6, x0, -1
            acc_load x1, x6
            acc_load x2, x5
            acc_exec x10
            acc_load x2, x6
            acc_load x3, x5
            acc_exec x11
            acc_load x3, x6
            acc_load x4, x5
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            sw x10, 10(x0)
            sw x11, 11(x0)
            sw x12, 12(x0)
            sw x13, 13(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
