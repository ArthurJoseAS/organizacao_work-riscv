addi x1, x0, 8
            addi x2, x0, 5
            addi x3, x0, -4
            addi x4, x0, -3
            addi x7, x0, 10
            acc_load x1, x2
            max x9, x1, x3
            mac x7, x9, x2
            sign x8, x3
            acc_load x3, x4
            acc_exec x10
            sw x7, 0(x0)
            sw x8, 1(x0)
            sw x9, 2(x0)
            sw x10, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
