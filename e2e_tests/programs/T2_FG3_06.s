addi x1, x0, 7
            addi x2, x0, 6
            addi x3, x0, 3
            addi x4, x0, 4
            acc_load x1, x2, x0, 0x20
            acc_load x3, x4, x0, 0x20
            acc_exec x10, x0, x0, 0x20
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
