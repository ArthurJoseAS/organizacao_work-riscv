addi x1, x0, -128
            acc_load x1, x1
            acc_load x1, x1
            acc_exec x13
            sw x13, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
