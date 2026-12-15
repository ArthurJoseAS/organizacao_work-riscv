lw x1, 10(x0)
            lb x2, 11(x0)
            lw x3, 12(x0)
            lw x4, 13(x0)
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            sw x10, 0(x0)
            lw x11, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
