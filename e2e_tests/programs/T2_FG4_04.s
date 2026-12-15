addi x1, x0, 0
            addi x2, x0, 1
            addi x3, x0, -1
            lui x4, 0x80000
            addi x5, x4, -1
            sign x10, x1
            sign x11, x2
            sign x12, x3
            sign x13, x4
            sign x14, x5
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
