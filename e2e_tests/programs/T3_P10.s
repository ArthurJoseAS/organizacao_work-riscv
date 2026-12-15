addi x10, x0, 5
            addi x11, x0, 6
            addi x12, x0, 2
            addi x13, x0, 3
            jal x1, neuron_sub
            addi x20, x0, 10
            mac x20, x20, x12
            max x21, x14, x20
            sign x22, x21
            acc_exec x0
            sw x14, 0(x0)
            sw x20, 1(x0)
            sw x21, 2(x0)
            sw x22, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
            j done_p10
        neuron_sub:
            acc_load x10, x11
            acc_load x12, x13
            acc_exec x14
            jalr x0, x1, 0
        done_p10:
