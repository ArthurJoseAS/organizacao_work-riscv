addi x1, x0, -128
            addi x2, x0, 127
            addi x3, x0, 10
            acc_load x1, x1
            acc_load x1, x1
            acc_exec x10
            acc_load x2, x2
            acc_load x2, x2
            acc_exec x11
            acc_load x1, x2
            acc_load x3, x3
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            addi x14, x0, 0
            addi x4, x0, 2
            mac x14, x13, x4
            sign x15, x14
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            sw x15, 5(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
