li x1, 0x11223344
            li x2, 0x55667788
            sw x1, 0(x0)
            sw x2, 63(x0)
            lw x10, 0(x0)
            lw x11, 63(x0)
            li x31, 0xCAFE0001
            sw x31, 62(x0)
