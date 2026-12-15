addi x1, x0, -15
            addi x2, x0, 4
            addi x3, x0, 1
            addi x4, x0, -1
            sign x5, x1
            bne x5, x4, fail
            max x6, x1, x2
            blt x6, x3, fail
            bge x6, x2, pass
        fail:
            addi x10, x0, 0
            j end
        pass:
            addi x10, x0, 1
        end:
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x10, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
