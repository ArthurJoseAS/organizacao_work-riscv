# Compilar os arquivos assembly

```bash
riscv64-linux-gnu-as test_code.s -o custom_test.o
```

# Rodar com o verilator

```bash
verilator --binary --timing --trace -Wno-fatal --Mdir build/core -o sim --top-module top   RV32I-main/single_cycle_processor/risc_v_32_i_pkg.sv   $(ls RV32I-main/single_cycle_processor/*.sv | grep -v 'risc_v_32_i_pkg')   RV32I-main/tb/top.sv
```

```bash
/build/core/sim +TEST=L_S_type +IMEM=L_S_type.txt +DMEM=Data_Memory_Load.txt   +TERMINATION=instruction_count +INSTRUCTION_COUNT=18 +WAVE=waves/L_S_type.vcd
```


# Rodar o teste das instruções novas

```bash
./build/core/sim +TEST=custom +IMEM=gtktest.txt \
  +TERMINATION=instruction_count +INSTRUCTION_COUNT=5 \
  +WAVE=waves/custom.vcd
```