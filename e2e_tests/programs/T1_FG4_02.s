addi x5, x0, 10
            addi x6, x0, 3
            addi x7, x0, 10
            mac x7, x5, x6
            sw x7, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
