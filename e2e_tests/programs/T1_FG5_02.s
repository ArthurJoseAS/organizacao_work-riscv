addi x1, x0, 12
            addi x2, x0, 3
            addi x3, x0, -8
            add x4, x1, x2
            sub x5, x2, x1
            sll x6, x1, x2
            slt x7, x3, x1
            sltu x8, x3, x1
            xor x9, x1, x2
            srl x10, x3, x2
            sra x11, x3, x2
            or x12, x1, x2
            and x13, x1, x2
            sw x4, 0(x0)
            sw x5, 1(x0)
            sw x10, 2(x0)
            sw x11, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
