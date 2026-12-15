addi x1, x0, 42
            fence
            ecall
            .word 0x00000000
            addi x2, x1, 8
            sw x2, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
