jal x1, top_word
            addi x10, x1, 100
            li x31, 0xCAFE0001
            sw x31, 63(x0)
            j end_pad
            .org 0xFC
        top_word:
            jalr x0, x1, 0
        end_pad:
