addi x1, x0, 55
            addi x2, x0, 99
            addi x0, x1, 123
            add x0, x1, x2
            lui x0, 0xABCDE
            lw x0, 0(x0)
            max x0, x1, x2
            acc_load x1, x2
            acc_load x1, x2
            acc_exec x0
            add x10, x0, x0
            sw x0, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
