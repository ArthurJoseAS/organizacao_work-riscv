addi x1, x0, 10
            addi x2, x0, 10
            acc_load x1, x2
            acc_load x1, x2
            acc_exec x0
            acc_exec x5
            sw x0, 0(x0)
            sw x5, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
