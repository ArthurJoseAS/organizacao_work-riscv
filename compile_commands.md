# Compilação e simulação

Execute os comandos na raiz do repositório.

## ModelSim 18.1

Com `vlib`, `vmap`, `vlog` e `vsim` no `PATH`, execute a suíte completa:

```bash
./e2e_tests/run_e2e.sh --tier all
```

Para manter os logs da execução, acrescente `--keep-tmp`. Se você usa um
shell Nix próprio para o ModelSim, pode indicá-lo com `MODELSIM_NIX_SHELL`.
O programa de exemplo `acc_test` é exercitado pela
suíte nos tiers 1 e 2. Para conferir apenas se os arquivos do programa
correspondem ao gerador, rode `python3 scripts/gen_acc_test.py --check`.

Na interface gráfica, abra `risc-v extension.mpf` e use **Compile All**.
O projeto usa caminhos relativos e compila o pacote antes dos módulos
que o importam. Para testar o acelerador isoladamente, simule
`work.tb_neuron_accelerator` ou `work.tb_neuron_accelerator_unit`.

## Verilator e GTKWave

O `shell.nix` fornece Verilator e GTKWave. Em sistemas com Nix, use
`nix-shell` ou autorize o `.envrc` com `direnv allow`. Esse ambiente não
instala o ModelSim.

```bash
rtl=RV32I-main/single_cycle_processor
mkdir -p build/core
verilator --binary --timing --trace -Wno-fatal --Mdir build/core -o sim \
  --top-module top "$rtl/risc_v_32_i_pkg.sv" \
  $(find "$rtl" -maxdepth 1 -name '*.sv' ! -name 'risc_v_32_i_pkg.sv' | sort) \
  RV32I-main/tb/top.sv

./build/core/sim +TEST=acc_test +IMEM=acc_test.txt \
  +DMEM=Data_Memory_Load.txt +WAVE=build/acc_test.vcd
gtkwave build/acc_test.vcd
```

Para as regressões do processador base:

```bash
./build/core/sim +TEST=L_S_type +IMEM=L_S_type.txt \
  +DMEM=Data_Memory_Load.txt +TERMINATION=completion_store
./build/core/sim +TEST=custom +IMEM=gtktest.txt \
  +TERMINATION=instruction_count +INSTRUCTION_COUNT=5
```
