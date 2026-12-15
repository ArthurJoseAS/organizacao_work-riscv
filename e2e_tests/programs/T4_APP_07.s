addi x1, x0, 0
            addi x2, x0, 32
            addi x3, x0, 40
        loop_8n:
            lw x10, 0(x1)
            lw x11, 1(x1)
            lw x12, 2(x1)
            lw x13, 3(x1)
            acc_load x10, x11
            acc_load x12, x13
            acc_exec x14
            sw x14, 0(x2)
            addi x1, x1, 4
            addi x2, x2, 1
            bne x2, x3, loop_8n
            li x31, 0xCAFE0001
            sw x31, 63(x0)
