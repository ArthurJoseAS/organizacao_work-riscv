addi x1, x0, -6
            addi x2, x0, -5
            addi x3, x0, 4
            addi x4, x0, -2
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x12
            sw x12, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
