addi x1, x0, 10
            addi x2, x0, 3
            add x3, x1, x2
            li x4, 0x12348085
            sw x4, 0(x1)
            sh x4, 1(x1)
            sb x4, 0(x3)
            lw x10, 0(x1)
            lh x11, 1(x1)
            lb x12, 0(x3)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
