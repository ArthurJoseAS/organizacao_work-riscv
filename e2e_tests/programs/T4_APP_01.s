addi x1, x0, 2
            addi x2, x0, -3
            addi x3, x0, -1
            addi x4, x0, 4
            addi x5, x0, 3
            addi x6, x0, -5
            addi x7, x0, -100
            addi x10, x0, 10
            addi x11, x0, -8
            acc_load x10, x1
            acc_load x11, x2
            acc_exec x12
            acc_load x10, x3
            acc_load x11, x4
            acc_exec x13
            acc_load x12, x5
            acc_load x13, x6
            acc_exec x14
            add x15, x14, x7
            sign x16, x15
            sw x14, 10(x0)
            sw x16, 11(x0)
            addi x10, x0, -5
            addi x11, x0, -5
            acc_load x10, x1
            acc_load x11, x2
            acc_exec x12
            acc_load x10, x3
            acc_load x11, x4
            acc_exec x13
            acc_load x12, x5
            acc_load x13, x6
            acc_exec x14
            add x15, x14, x7
            sign x16, x15
            sw x14, 12(x0)
            sw x16, 13(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
