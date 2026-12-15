addi x1, x0, 10
            addi x2, x0, 3
            addi x3, x0, -5
            addi x4, x0, -12
            max x10, x1, x2
            max x11, x3, x4
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
