addi x5, x0, 10
            addi x6, x0, 3
            max x7, x5, x6
            mac x7, x5, x6
            sign x8, x7
            sw x7, 0(x0)
            sw x8, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
