lui x1, 0x80000
            addi x2, x1, -1
            addi x3, x0, -1
            addi x4, x0, -2
            addi x5, x0, 42
            max x10, x2, x1
            max x11, x3, x4
            max x12, x5, x5
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
