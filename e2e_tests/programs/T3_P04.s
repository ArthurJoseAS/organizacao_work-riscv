addi x1, x0, 9
            addi x2, x0, 4
            addi x3, x0, -3
            addi x4, x0, 6
            addi x7, x0, 10
            acc_load x1, x2
            max x5, x1, x3
            sign x6, x3
            acc_load x3, x4
            acc_exec x10
            mac x7, x10, x2
            max x11, x7, x5
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x10, 2(x0)
            sw x7, 3(x0)
            sw x11, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
