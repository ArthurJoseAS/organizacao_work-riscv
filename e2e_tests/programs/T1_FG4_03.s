addi x1, x0, 40
            addi x2, x0, -7
            addi x3, x0, 0
            sign x10, x1
            sign x11, x2
            sign x12, x3
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
