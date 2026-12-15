lui x1, 0x80000
            addi x2, x0, 31
            addi x3, x0, 1
            sra x10, x1, x2
            srl x11, x1, x2
            sll x12, x3, x2
            slt x13, x1, x3
            sltu x14, x1, x3
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
