addi x1, x0, 12
            addi x2, x0, -5
            addi x3, x0, 3
            addi x4, x0, 4
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x10
            addi x3, x0, 5
            addi x4, x0, -6
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x11
            addi x3, x0, -2
            addi x4, x0, -3
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            beq x13, x10, c0
            beq x13, x11, c1
            addi x14, x0, 2
            j save_cls
        c0: addi x14, x0, 0
            j save_cls
        c1: addi x14, x0, 1
        save_cls:
            sw x13, 10(x0)
            sw x14, 11(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
