li x1, 0x12344ffb
            li x2, 0x56789ffa
            li x3, 0xabcd0000
            acc_load x1, x2
            acc_load x3, x3
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
