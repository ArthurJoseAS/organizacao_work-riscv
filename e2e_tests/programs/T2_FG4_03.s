addi x7, x0, 5
            addi x6, x0, 3
            mac x7, x7, x6
            addi x8, x0, 4
            mac x8, x6, x8
            sw x7, 0(x0)
            sw x8, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
