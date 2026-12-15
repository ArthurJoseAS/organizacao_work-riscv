addi x1, x0, 6
            addi x2, x0, 7
            addi x3, x0, 4
            addi x4, x0, 5
            addi x5, x0, 99
            acc_load x1, x2
            beq x1, x1, safe
            acc_load x5, x5
        safe:
            acc_load x3, x4
            acc_exec x10
            addi x6, x0, 50
            blt x6, x10, ok
            addi x11, x0, -1
            j store
        ok:
            addi x11, x0, 1
        store:
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
