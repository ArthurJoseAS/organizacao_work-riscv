addi x5, x0, 6
            addi x6, x0, 11
            addi x7, x0, 22
            addi x8, x0, 33
            acc_load x5, x5
            acc_load x5, x5
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
