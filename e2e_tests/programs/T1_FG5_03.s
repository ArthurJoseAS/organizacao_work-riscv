addi x1, x0, -16
            slti x2, x1, -10
            sltiu x3, x1, 10
            xori x4, x1, 0x0FF
            ori x5, x0, 0x123
            andi x6, x5, 0x0F0
            slli x7, x6, 4
            srli x8, x1, 4
            srai x9, x1, 2
            sw x2, 0(x0)
            sw x3, 1(x0)
            sw x7, 2(x0)
            sw x8, 3(x0)
            sw x9, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
