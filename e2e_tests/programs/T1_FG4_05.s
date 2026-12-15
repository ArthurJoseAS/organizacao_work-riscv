addi x5, x0, -3
            addi x6, x0, 4
            addi x7, x0, 100
            addi x11, x0, -5
            max x9, x5, x6
            mac x7, x9, x11
            sign x8, x7
            sw x9, 0(x0)
            sw x7, 1(x0)
            sw x8, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
