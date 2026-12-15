addi x1, x0, 10
            addi x2, x0, 2
            sub x3, x1, x2
            addi x4, x0, -16
            srai x5, x4, 2
            addi x6, x0, 5
            acc_load x3, x5
            acc_load x1, x6
            acc_exec x10
            addi x11, x10, 100
            sub x12, x10, x1
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
