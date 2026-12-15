lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            lw x5, 4(x0)
            lw x6, 5(x0)
            lw x7, 6(x0)
            lw x8, 7(x0)
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            acc_load x5, x6
            acc_load x7, x8
            acc_exec x11
            add x12, x10, x11
            addi x13, x12, -50
            max x14, x13, x0
            addi x15, x12, -10
            max x16, x15, x0
            sw x14, 10(x0)
            sw x16, 11(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
