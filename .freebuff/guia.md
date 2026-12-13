Nada de Sail/QEMU. Foco total no Verilog. Isto é o que falta, em ordem.

## 1. Ajustes mínimos no código atual (2 arquivos)

| Arquivo | Mudança | Por quê |
|---|---|---|
| `single_cycle_processor/risc_v_32_i_pkg.sv` | trocar `parameter XLEN` e `parameter REG_ADDR_WIDTH` por `localparam` | o Icarus não aceita `parameter` nesse escopo |
| `tb/top.sv` linhas 211 e 216 | remover o `force`/`release` de `PrCore.regfile.read_address_1_i` e ler o registrador direto | Verilator não aceita `force` em porta; o resultado é o mesmo, porque `register[0]` nunca é escrito |

## 2. As três instruções (vale 5,0 + 3,0)

| Inst | Codificação | Comportamento |
|---|---|---|
| `max` | opcode `0001011`, funct3 `001` (com sinal) e `000` (sem sinal), funct7 `0` | rd = maior(rs1, rs2) |
| `mac` | opcode `0001011`, funct3 `010` | rd = rd + rs1×rs2 |
| `sign` | opcode `0001011`, funct3 `011`, formato I | rd = −1 se rs1<0, 0 se =0, +1 se >0 |

Essa codificação já está validada: o montador gera `0x0062838B` para `maxu` e `0x0002B30B` para `sign`, como o Sail descreve.

**Mudanças por arquivo:**

1. **`risc_v_32_i_pkg.sv`** — adicionar `OP_MAXU`, `OP_MAXS`, `OP_MAC`, `OP_SIGN` no enum `alu_select_e`. Há bits livres. Não precisa de valor novo em `RD_MUX`: o resultado sai pela ULA.
2. **`ArithmeticLogicUnit.sv`** — um `input` novo `alu_port_c_i` (o acumulador do `mac`) e 4 casos novos:
   - `OP_MAXU`: `alu_a > alu_b` sem sinal → devolve `a` ou `b`
   - `OP_MAXS`: igual, com `$signed`
   - `OP_MAC`: `alu_c + alu_a * alu_b`, truncado em 32 bits
   - `OP_SIGN`: `−1`, `0` ou `1`
3. **`RegisterFile.sv`** — um terceiro porto de leitura (`read_address_3_i` / `read_data_3_o`) com endereço `instruction[11:7]`. Só assim o `mac` lê `rd` como acumulador.
4. **`CoreControlUnit.sv`** — um `case` novo para opcode `7'b0001011`, com `unique case(funct3_i)` escolhendo a instrução. Para as três: `reg_write_enable = 1`, `execute_port_a_sel = 1`, `execute_port_b_sel = 1`, `reg_write_data_sel = RD_MUX_ALU`, `data_memory_write_enable = 0`, `pc_mux_sel = 0`.
5. **`ProcessorCore.sv`** — ligar `alu_port_c` ao `read_data_3` do register file, e ligar o porto 3 ao `instruction[11:7]`.

## 3. Testes e simulação (vale 2,0)

O `tb/top.sv` já faz quase tudo: lê `expected/<TEST>_expected.txt`, confere registradores e memória, e imprime PASS/FAIL. Falta só:

- **3 programas de teste** em `.txt` de instruções (formato `$readmemh`, 64 palavras). Um para `max`, um para `mac`, um para `sign` — no `sign`, os três casos: positivo, zero e negativo.
- **3 arquivos `expected/`** no formato que o testbench já lê: `REGISTER <n> <hex>`, `MEMORY <n> <hex>`, `COMPLETE <end> <valor>`.
- **Um script de simulação** (ex.: `run.sh`) que compila e roda cada teste. Sem isso, cada execução manual é um comando longo.
- **`InstructionMemory.sv`**: ele tem o nome do arquivo fixo (`R_type.txt`). Precisa aceitar o arquivo do teste (por parâmetro ou por `+plusarg`).

## 4. Entrega

- RTL modificado: os 5 arquivos acima.
- Testbench rodando, com log de PASS nos três testes.
- 1 captura de onda no GTKWave (opcional, mas ajuda no relatório).
- Tabela de codificação e diagrama do datapath com o caminho novo — é o que a professora chama de "integração ao processador".

## Ordem de trabalho
1. Corrigir o testbench e o package, e rodar o teste `R_type` atual no Verilator — isso valida o ambiente.
2. Implementar `sign` primeiro (é a mais simples), validar.
3. Implementar `max` (sem porto novo), validar.
4. Implementar `mac` (precisa do porto 3), validar.
5. Gerar os programas finais e o relatório.

Começo pela etapa 1 agora?