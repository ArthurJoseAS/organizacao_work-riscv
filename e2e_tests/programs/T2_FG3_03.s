addi x15, x0, 777
            addi x1, x0, 127
            addi x2, x0, -128
            acc_load x0, x1, x15
            acc_load x2, x0, x15
            acc_exec x10
            sw x15, 0(x0)
            sw x10, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
