addi x1, x0, 3
            addi x2, x0, 19
            sub x3, x1, x2
            srai x4, x3, 1
            max x5, x3, x4
            addi x6, x0, 100
            mac x6, x5, x1
            sign x7, x6
            xor x8, x6, x7
            add x9, x8, x5
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x7, 2(x0)
            sw x9, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
