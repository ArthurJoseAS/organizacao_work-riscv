li x5, 10
li x6, 3
.insn r 0b0001011, 0, 0, x7, x5, x6   # max  x7, x5, x6 -> 10
.insn r 0b0001011, 2, 0, x7, x5, x6   # mac  x7, x5, x6 -> 10 + 10*3 = 40
.insn r 0b0001011, 3, 0, x8, x7, x0   # sign x8, x7     -> +1