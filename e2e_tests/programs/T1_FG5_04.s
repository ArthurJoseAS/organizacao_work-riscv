lui x1, 0x12345
            auipc x2, 1
            addi x3, x0, -5
            addi x4, x0, 5
            addi x15, x0, 0
            beq x3, x3, b1
            addi x15, x0, 999
        b1: bne x3, x4, b2
            addi x15, x0, 999
        b2: blt x3, x4, b3
            addi x15, x0, 999
        b3: bge x4, x3, b4
            addi x15, x0, 999
        b4: bltu x4, x3, b5
            addi x15, x0, 999
        b5: bgeu x3, x4, b6
            addi x15, x0, 999
        b6: jal x5, fn
            addi x10, x0, 42
            j done
        fn: addi x11, x0, 77
            jalr x6, x5, 0
        done:
            sw x1, 0(x0)
            sw x2, 1(x0)
            sw x10, 2(x0)
            sw x11, 3(x0)
            sw x15, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
