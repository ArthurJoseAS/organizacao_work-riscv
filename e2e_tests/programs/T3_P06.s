lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            addi x10, x0, 0
            mac x10, x1, x2
            mac x10, x3, x4
            max x11, x1, x3
            sign x12, x10
            sw x10, 10(x0)
            sw x11, 11(x0)
            sw x12, 12(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
