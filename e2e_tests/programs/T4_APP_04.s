addi x1, x0, 0
            addi x2, x0, 10
            addi x3, x0, 14
        loop_denoise:
            lw x5, 0(x1)
            slli x6, x5, 1
            addi x6, x6, -10
            max x7, x6, x0
            sw x7, 0(x2)
            addi x1, x1, 1
            addi x2, x2, 1
            bne x2, x3, loop_denoise
            li x31, 0xCAFE0001
            sw x31, 63(x0)
