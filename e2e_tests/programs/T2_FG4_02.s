lui x1, 0x80000
            addi x10, x1, -1
            addi x2, x0, 1
            mac x10, x2, x2
            addi x11, x0, 100
            addi x3, x0, -10
            addi x4, x0, 5
            mac x11, x3, x4
            mac x0, x3, x4
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
