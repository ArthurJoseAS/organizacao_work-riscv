#!/usr/bin/env python3
"""
Bit-exact Python reference oracle and RV32I + OP_CUSTOM_0 assembler
for the RISC-V Neural Accelerator E2E test suite.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

MASK32 = 0xFFFFFFFF

OP_R_TYPE = 0x33
OP_I_LOAD_TYPE = 0x03
OP_I_ALU_TYPE = 0x13
OP_I_FENCE_TYPE = 0x0F
OP_U_AUIPC_TYPE = 0x17
OP_S_TYPE = 0x23
OP_U_LUI_TYPE = 0x37
OP_B_TYPE = 0x63
OP_I_JALR_TYPE = 0x67
OP_J_TYPE = 0x6F
OP_I_ECALL_TYPE = 0x73
OP_CUSTOM_0 = 0x0B

NOP_WORD = 0x00000013  # addi x0, x0, 0


def u32(x: int) -> int:
    return x & MASK32


def s32(x: int) -> int:
    x &= MASK32
    return x - 0x100000000 if (x & 0x80000000) else x


def s8(x: int) -> int:
    x &= 0xFF
    return x - 0x100 if (x & 0x80) else x


def sext(val: int, bits: int) -> int:
    mask = (1 << bits) - 1
    val &= mask
    sign = 1 << (bits - 1)
    return val - (1 << bits) if (val & sign) else val


def neuron_combinational(x1: int, w1: int, x2: int, w2: int) -> int:
    """Bit-exact Etapa 1 NeuronAccelerator golden model."""
    p1 = s8(x1) * s8(w1)  # signed 16-bit exact product
    p2 = s8(x2) * s8(w2)  # signed 16-bit exact product
    total = p1 + p2       # 32-bit sign-extended sum: max +32768, min -32512
    return total if total > 0 else 0


@dataclass
class AcceleratorUnitState:
    x1_reg: int = 0
    w1_reg: int = 0
    x2_reg: int = 0
    w2_reg: int = 0
    load_idx: int = 0

    def reset(self) -> None:
        self.x1_reg = 0
        self.w1_reg = 0
        self.x2_reg = 0
        self.w2_reg = 0
        self.load_idx = 0

    def output(self) -> int:
        return u32(neuron_combinational(self.x1_reg, self.w1_reg, self.x2_reg, self.w2_reg))

    def step(self, load_en: int, exec_en: int, op_x: int, op_w: int) -> int:
        """Models combinational output during cycle, then posedge update."""
        comb_out = self.output()
        if load_en:
            if self.load_idx == 0:
                self.x1_reg = s8(op_x & 0xFF)
                self.w1_reg = s8(op_w & 0xFF)
            else:
                self.x2_reg = s8(op_x & 0xFF)
                self.w2_reg = s8(op_w & 0xFF)
            self.load_idx ^= 1
        elif exec_en:
            self.load_idx = 0
        return comb_out


class RISCVCoreOracle:
    """Bit-exact model of ProcessorCore + InstructionMemory + DataMemory."""

    def __init__(self, imem: Sequence[int], dmem: Optional[Sequence[int]] = None):
        if len(imem) > 64:
            raise ValueError(f"IMEM overflow: {len(imem)} > 64")
        if dmem is not None and len(dmem) > 64:
            raise ValueError(f"DMEM overflow: {len(dmem)} > 64")
        self.imem: List[int] = [u32(w) for w in imem] + [0] * (64 - len(imem))
        self.dmem: List[int] = ([u32(w) for w in dmem] + [0] * (64 - len(dmem))) if dmem is not None else [0] * 64
        self.regs: List[int] = [0] * 32
        self.pc: int = 0
        self.acc: AcceleratorUnitState = AcceleratorUnitState()
        self.cycles: int = 0
        self.retire_log: List[Dict[str, object]] = []

    def _write_reg(self, rd: int, val: int) -> None:
        if rd != 0:
            self.regs[rd] = u32(val)

    def step(self) -> Dict[str, object]:
        word_idx = self.pc >> 2
        if not (0 <= word_idx < 64):
            raise RuntimeError(f"PC out of 64-word IMEM bounds: 0x{self.pc:08x}")
        inst = self.imem[word_idx]
        opcode = inst & 0x7F
        rd = (inst >> 7) & 0x1F
        funct3 = (inst >> 12) & 0x7
        rs1 = (inst >> 15) & 0x1F
        rs2 = (inst >> 20) & 0x1F
        funct7_b5 = (inst >> 30) & 0x1

        v1 = self.regs[rs1]
        v2 = self.regs[rs2]
        vc = self.regs[rd]
        next_pc = u32(self.pc + 4)
        mem_write: Optional[Tuple[int, int]] = None
        reg_written = False

        if opcode == OP_R_TYPE:
            key = (funct7_b5 << 3) | funct3
            if key == 0b0000:
                self._write_reg(rd, v1 + v2)
            elif key == 0b1000:
                self._write_reg(rd, v1 - v2)
            elif key == 0b0001:
                self._write_reg(rd, v1 << (v2 & 0x1F))
            elif key == 0b0010:
                self._write_reg(rd, 1 if s32(v1) < s32(v2) else 0)
            elif key == 0b0011:
                self._write_reg(rd, 1 if v1 < v2 else 0)
            elif key == 0b0100:
                self._write_reg(rd, v1 ^ v2)
            elif key == 0b0101:
                self._write_reg(rd, v1 >> (v2 & 0x1F))
            elif key == 0b1101:
                self._write_reg(rd, s32(v1) >> (v2 & 0x1F))
            elif key == 0b0110:
                self._write_reg(rd, v1 | v2)
            elif key == 0b0111:
                self._write_reg(rd, v1 & v2)
            else:
                self._write_reg(rd, 0)
            reg_written = rd != 0

        elif opcode == OP_I_ALU_TYPE:
            imm_i = sext(inst >> 20, 12)
            if funct3 == 0:
                self._write_reg(rd, v1 + imm_i)
            elif funct3 == 2:
                self._write_reg(rd, 1 if s32(v1) < imm_i else 0)
            elif funct3 == 3:
                self._write_reg(rd, 1 if v1 < u32(imm_i) else 0)
            elif funct3 == 4:
                self._write_reg(rd, v1 ^ u32(imm_i))
            elif funct3 == 6:
                self._write_reg(rd, v1 | u32(imm_i))
            elif funct3 == 7:
                self._write_reg(rd, v1 & u32(imm_i))
            elif funct3 == 1:
                self._write_reg(rd, v1 << (imm_i & 0x1F))
            elif funct3 == 5:
                sh = imm_i & 0x1F
                self._write_reg(rd, (s32(v1) >> sh) if funct7_b5 else (v1 >> sh))
            reg_written = rd != 0

        elif opcode == OP_I_LOAD_TYPE:
            addr = u32(v1 + sext(inst >> 20, 12))
            if not (0 <= addr < 64):
                raise RuntimeError(f"DMEM load out of bounds: {addr}")
            w = self.dmem[addr]
            if funct3 == 0:
                self._write_reg(rd, sext(w & 0xFF, 8))
            elif funct3 == 1:
                self._write_reg(rd, sext(w & 0xFFFF, 16))
            elif funct3 == 2:
                self._write_reg(rd, w)
            elif funct3 == 4:
                self._write_reg(rd, w & 0xFF)
            elif funct3 == 5:
                self._write_reg(rd, w & 0xFFFF)
            else:
                self._write_reg(rd, w)
            reg_written = rd != 0

        elif opcode == OP_S_TYPE:
            imm_s = sext(((inst >> 25) << 5) | ((inst >> 7) & 0x1F), 12)
            addr = u32(v1 + imm_s)
            if not (0 <= addr < 64):
                raise RuntimeError(f"DMEM store out of bounds: {addr}")
            if funct3 == 0:
                val = v2 & 0xFF
            elif funct3 == 1:
                val = v2 & 0xFFFF
            else:
                val = v2
            self.dmem[addr] = u32(val)
            mem_write = (addr, u32(val))

        elif opcode == OP_B_TYPE:
            imm_b = sext(
                (((inst >> 31) & 1) << 12)
                | (((inst >> 7) & 1) << 11)
                | (((inst >> 25) & 0x3F) << 5)
                | (((inst >> 8) & 0xF) << 1),
                13,
            )
            taken = (
                (funct3 == 0 and v1 == v2)
                or (funct3 == 1 and v1 != v2)
                or (funct3 == 4 and s32(v1) < s32(v2))
                or (funct3 == 5 and s32(v1) >= s32(v2))
                or (funct3 == 6 and v1 < v2)
                or (funct3 == 7 and v1 >= v2)
            )
            if taken:
                next_pc = u32(self.pc + imm_b)

        elif opcode == OP_U_LUI_TYPE:
            self._write_reg(rd, inst & 0xFFFFF000)
            reg_written = rd != 0

        elif opcode == OP_U_AUIPC_TYPE:
            self._write_reg(rd, self.pc + (inst & 0xFFFFF000))
            reg_written = rd != 0

        elif opcode == OP_J_TYPE:
            imm_j = sext(
                (((inst >> 31) & 1) << 20)
                | (((inst >> 12) & 0xFF) << 12)
                | (((inst >> 20) & 1) << 11)
                | (((inst >> 21) & 0x3FF) << 1),
                21,
            )
            self._write_reg(rd, next_pc)
            reg_written = rd != 0
            next_pc = u32(self.pc + imm_j)

        elif opcode == OP_I_JALR_TYPE:
            imm_i = sext(inst >> 20, 12)
            self._write_reg(rd, next_pc)
            reg_written = rd != 0
            next_pc = u32(v1 + imm_i)

        elif opcode == OP_CUSTOM_0:
            if funct3 == 0:  # max
                self._write_reg(rd, v1 if s32(v1) > s32(v2) else v2)
                reg_written = rd != 0
            elif funct3 == 2:  # mac
                self._write_reg(rd, vc + (s32(v1) * s32(v2)))
                reg_written = rd != 0
            elif funct3 == 3:  # sign
                res = 0 if v1 == 0 else (0xFFFFFFFF if (v1 & 0x80000000) else 1)
                self._write_reg(rd, res)
                reg_written = rd != 0
            elif funct3 == 4:  # acc_load
                self.acc.step(1, 0, v1, v2)
            elif funct3 == 5:  # acc_exec
                res = self.acc.step(0, 1, 0, 0)
                self._write_reg(rd, res)
                reg_written = rd != 0
            # unmapped funct3 (1, 6, 7): architectural NOP

        # OP_I_FENCE_TYPE (0x0F), OP_I_ECALL_TYPE (0x73), and unknowns are architectural NOPs

        entry = {
            "cycle": self.cycles + 1,
            "pc": self.pc,
            "instruction": inst,
            "pc_next": next_pc,
            "mem_write": mem_write,
            "reg_write": reg_written,
            "rd": rd,
            "rd_val": self.regs[rd] if reg_written else 0,
        }
        self.retire_log.append(entry)
        self.pc = next_pc
        self.cycles += 1
        return entry

    def run_until_complete(self, complete_addr: int, complete_val: int, max_cycles: int = 50) -> int:
        target_val = u32(complete_val)
        while self.cycles < max_cycles:
            info = self.step()
            if info["mem_write"] == (complete_addr, target_val):
                return self.cycles
        raise TimeoutError(f"Exceeded {max_cycles} cycles without completion store to dmem[{complete_addr}]=0x{target_val:08x}")

    def run_instruction_count(self, count: int) -> int:
        for _ in range(count):
            self.step()
        return self.cycles


# ---------------------------------------------------------------------------
# RV32I + OP_CUSTOM_0 Assembler
# ---------------------------------------------------------------------------

ABI_REGS: Dict[str, int] = {
    "zero": 0, "ra": 1, "sp": 2, "gp": 3, "tp": 4,
    "t0": 5, "t1": 6, "t2": 7,
    "s0": 8, "fp": 8, "s1": 9,
    "a0": 10, "a1": 11, "a2": 12, "a3": 13, "a4": 14, "a5": 15, "a6": 16, "a7": 17,
    "s2": 18, "s3": 19, "s4": 20, "s5": 21, "s6": 22, "s7": 23, "s8": 24, "s9": 25, "s10": 26, "s11": 27,
    "t3": 28, "t4": 29, "t5": 30, "t6": 31,
}
for _i in range(32):
    ABI_REGS[f"x{_i}"] = _i


def parse_reg(tok: str) -> int:
    key = tok.strip().lower()
    if key not in ABI_REGS:
        raise ValueError(f"Invalid register '{tok}'")
    return ABI_REGS[key]


def parse_int(tok: str) -> int:
    s = tok.strip().lower()
    return int(s, 0)


def enc_r(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, opcode: int = OP_R_TYPE) -> int:
    return (
        ((funct7 & 0x7F) << 25)
        | ((rs2 & 0x1F) << 20)
        | ((rs1 & 0x1F) << 15)
        | ((funct3 & 0x7) << 12)
        | ((rd & 0x1F) << 7)
        | (opcode & 0x7F)
    )


def enc_i(imm: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    return (
        ((imm & 0xFFF) << 20)
        | ((rs1 & 0x1F) << 15)
        | ((funct3 & 0x7) << 12)
        | ((rd & 0x1F) << 7)
        | (opcode & 0x7F)
    )


def enc_s(imm: int, rs2: int, rs1: int, funct3: int, opcode: int = OP_S_TYPE) -> int:
    imm12 = imm & 0xFFF
    return (
        (((imm12 >> 5) & 0x7F) << 25)
        | ((rs2 & 0x1F) << 20)
        | ((rs1 & 0x1F) << 15)
        | ((funct3 & 0x7) << 12)
        | ((imm12 & 0x1F) << 7)
        | (opcode & 0x7F)
    )


def enc_b(offset: int, rs2: int, rs1: int, funct3: int, opcode: int = OP_B_TYPE) -> int:
    if offset % 2 != 0 or offset < -4096 or offset > 4094:
        raise ValueError(f"Branch offset out of range: {offset}")
    imm13 = offset & 0x1FFF
    b12 = (imm13 >> 12) & 0x1
    b11 = (imm13 >> 11) & 0x1
    b10_5 = (imm13 >> 5) & 0x3F
    b4_1 = (imm13 >> 1) & 0xF
    return (
        (b12 << 31)
        | (b10_5 << 25)
        | ((rs2 & 0x1F) << 20)
        | ((rs1 & 0x1F) << 15)
        | ((funct3 & 0x7) << 12)
        | (b4_1 << 8)
        | (b11 << 7)
        | (opcode & 0x7F)
    )


def enc_u(imm20: int, rd: int, opcode: int) -> int:
    return (((imm20 & 0xFFFFF) << 12) | ((rd & 0x1F) << 7) | (opcode & 0x7F))


def enc_j(offset: int, rd: int, opcode: int = OP_J_TYPE) -> int:
    if offset % 2 != 0 or offset < -(1 << 20) or offset > (1 << 20) - 2:
        raise ValueError(f"JAL offset out of range: {offset}")
    imm21 = offset & 0x1FFFFF
    j20 = (imm21 >> 20) & 0x1
    j19_12 = (imm21 >> 12) & 0xFF
    j11 = (imm21 >> 11) & 0x1
    j10_1 = (imm21 >> 1) & 0x3FF
    return (
        (j20 << 31)
        | (j10_1 << 21)
        | (j11 << 20)
        | (j19_12 << 12)
        | ((rd & 0x1F) << 7)
        | (opcode & 0x7F)
    )


def enc_custom0(funct3: int, rd: int = 0, rs1: int = 0, rs2: int = 0, funct7: int = 0) -> int:
    return enc_r(funct7=funct7, rs2=rs2, rs1=rs1, funct3=funct3, rd=rd, opcode=OP_CUSTOM_0)


_MEM_OP_RE = re.compile(r"^([^()]+)\(([^()]+)\)$")


def _parse_mem_operand(arg: str) -> Tuple[int, int]:
    m = _MEM_OP_RE.match(arg.strip())
    if not m:
        raise ValueError(f"Expected imm(rs1), got '{arg}'")
    imm = parse_int(m.group(1))
    rs1 = parse_reg(m.group(2))
    return imm, rs1


def _strip_comment(line: str) -> str:
    for sep in ("#", "//", ";"):
        if sep in line:
            line = line.split(sep, 1)[0]
    return line.strip()


def _split_operands(rest: str) -> List[str]:
    if not rest.strip():
        return []
    return [p.strip() for p in rest.split(",")]


_R_SPEC = {
    "add": (0x00, 0),
    "sub": (0x20, 0),
    "sll": (0x00, 1),
    "slt": (0x00, 2),
    "sltu": (0x00, 3),
    "xor": (0x00, 4),
    "srl": (0x00, 5),
    "sra": (0x20, 5),
    "or": (0x00, 6),
    "and": (0x00, 7),
}

_I_ALU_SPEC = {
    "addi": 0,
    "slti": 2,
    "sltiu": 3,
    "xori": 4,
    "ori": 6,
    "andi": 7,
}

_I_SHIFT_SPEC = {
    "slli": (0x00, 1),
    "srli": (0x00, 5),
    "srai": (0x20, 5),
}

_LOAD_SPEC = {
    "lb": 0,
    "lh": 1,
    "lw": 2,
    "lbu": 4,
    "lhu": 5,
}

_STORE_SPEC = {
    "sb": 0,
    "sh": 1,
    "sw": 2,
}

_BRANCH_SPEC = {
    "beq": 0,
    "bne": 1,
    "blt": 4,
    "bge": 5,
    "bltu": 6,
    "bgeu": 7,
}


def _expand_pseudo(mnem: str, ops: List[str]) -> List[Tuple[str, List[str]]]:
    if mnem == "nop":
        return [("addi", ["x0", "x0", "0"])]
    if mnem == "mv":
        return [("addi", [ops[0], ops[1], "0"])]
    if mnem == "not":
        return [("xori", [ops[0], ops[1], "-1"])]
    if mnem == "neg":
        return [("sub", [ops[0], "x0", ops[1]])]
    if mnem == "seqz":
        return [("sltiu", [ops[0], ops[1], "1"])]
    if mnem == "snez":
        return [("sltu", [ops[0], "x0", ops[1]])]
    if mnem == "sltz":
        return [("slt", [ops[0], ops[1], "x0"])]
    if mnem == "sgtz":
        return [("slt", [ops[0], "x0", ops[1]])]
    if mnem == "j":
        return [("jal", ["x0", ops[0]])]
    if mnem == "ret":
        return [("jalr", ["x0", "x1", "0"])]
    if mnem == "jr":
        return [("jalr", ["x0", ops[0], "0"])]
    if mnem == "beqz":
        return [("beq", [ops[0], "x0", ops[1]])]
    if mnem == "bnez":
        return [("bne", [ops[0], "x0", ops[1]])]
    if mnem == "bltz":
        return [("blt", [ops[0], "x0", ops[1]])]
    if mnem == "bgez":
        return [("bge", [ops[0], "x0", ops[1]])]
    if mnem == "blez":
        return [("bge", ["x0", ops[0], ops[1]])]
    if mnem == "bgtz":
        return [("blt", ["x0", ops[0], ops[1]])]
    if mnem == "bgt":
        return [("blt", [ops[1], ops[0], ops[2]])]
    if mnem == "ble":
        return [("bge", [ops[1], ops[0], ops[2]])]
    if mnem == "bgtu":
        return [("bltu", [ops[1], ops[0], ops[2]])]
    if mnem == "bleu":
        return [("bgeu", [ops[1], ops[0], ops[2]])]
    if mnem == "li":
        rd = ops[0]
        val = parse_int(ops[1])
        val_s32 = s32(val)
        if -2048 <= val_s32 <= 2047:
            return [("addi", [rd, "x0", str(val_s32)])]
        hi = ((val_s32 + 0x800) >> 12) & 0xFFFFF
        lo = sext(val_s32 & 0xFFF, 12)
        out: List[Tuple[str, List[str]]] = [("lui", [rd, hex(hi)])]
        if lo != 0:
            out.append(("addi", [rd, rd, str(lo)]))
        return out
    return [(mnem, ops)]


def assemble(source: Union[str, Sequence[str]]) -> List[int]:
    """Assemble RV32I + OP_CUSTOM_0 assembly into a list of 32-bit machine words."""
    lines = source.splitlines() if isinstance(source, str) else list(source)
    labels: Dict[str, int] = {}
    items: List[Tuple[int, str, List[str]]] = []
    pc = 0

    for raw_line in lines:
        line = _strip_comment(raw_line)
        while ":" in line:
            lbl, rest = line.split(":", 1)
            lbl_name = lbl.strip()
            if not lbl_name or any(ch.isspace() for ch in lbl_name):
                break
            if lbl_name in labels:
                raise ValueError(f"Duplicate label '{lbl_name}'")
            labels[lbl_name] = pc
            line = rest.strip()
        if not line:
            continue

        parts = line.split(None, 1)
        mnem = parts[0].lower()
        ops = _split_operands(parts[1] if len(parts) > 1 else "")

        if mnem == ".org":
            target_pc = parse_int(ops[0])
            if target_pc < pc or target_pc % 4 != 0:
                raise ValueError(f"Invalid .org {target_pc} at pc={pc}")
            while pc < target_pc:
                items.append((pc, "addi", ["x0", "x0", "0"]))
                pc += 4
            continue

        for exp_m, exp_ops in _expand_pseudo(mnem, ops):
            items.append((pc, exp_m, exp_ops))
            pc += 4

    words: List[int] = []
    for cur_pc, mnem, ops in items:
        if mnem == ".word":
            words.append(u32(parse_int(ops[0])))
        elif mnem == ".insn":
            # Support .insn r opcode, funct3, funct7, rd, rs1, rs2
            kind = ops[0].lower().split()
            if kind[0] == "r":
                opcode = parse_int(kind[1])
                funct3 = parse_int(ops[1])
                funct7 = parse_int(ops[2])
                rd = parse_reg(ops[3])
                rs1 = parse_reg(ops[4])
                rs2 = parse_reg(ops[5])
                words.append(enc_r(funct7, rs2, rs1, funct3, rd, opcode))
            else:
                raise ValueError(f"Unsupported .insn format: {ops}")
        elif mnem in _R_SPEC:
            f7, f3 = _R_SPEC[mnem]
            rd, rs1, rs2 = parse_reg(ops[0]), parse_reg(ops[1]), parse_reg(ops[2])
            words.append(enc_r(f7, rs2, rs1, f3, rd, OP_R_TYPE))
        elif mnem in _I_ALU_SPEC:
            f3 = _I_ALU_SPEC[mnem]
            rd, rs1, imm = parse_reg(ops[0]), parse_reg(ops[1]), parse_int(ops[2])
            words.append(enc_i(imm, rs1, f3, rd, OP_I_ALU_TYPE))
        elif mnem in _I_SHIFT_SPEC:
            f7, f3 = _I_SHIFT_SPEC[mnem]
            rd, rs1, shamt = parse_reg(ops[0]), parse_reg(ops[1]), parse_int(ops[2])
            if not (0 <= shamt < 32):
                raise ValueError(f"Shift amount out of range: {shamt}")
            words.append(enc_i((f7 << 5) | shamt, rs1, f3, rd, OP_I_ALU_TYPE))
        elif mnem in _LOAD_SPEC:
            f3 = _LOAD_SPEC[mnem]
            rd = parse_reg(ops[0])
            if len(ops) == 2:
                imm, rs1 = _parse_mem_operand(ops[1])
            else:
                rs1, imm = parse_reg(ops[1]), parse_int(ops[2])
            words.append(enc_i(imm, rs1, f3, rd, OP_I_LOAD_TYPE))
        elif mnem in _STORE_SPEC:
            f3 = _STORE_SPEC[mnem]
            rs2 = parse_reg(ops[0])
            if len(ops) == 2:
                imm, rs1 = _parse_mem_operand(ops[1])
            else:
                rs1, imm = parse_reg(ops[1]), parse_int(ops[2])
            words.append(enc_s(imm, rs2, rs1, f3, OP_S_TYPE))
        elif mnem in _BRANCH_SPEC:
            f3 = _BRANCH_SPEC[mnem]
            rs1, rs2 = parse_reg(ops[0]), parse_reg(ops[1])
            target = ops[2].strip()
            offset = (labels[target] - cur_pc) if target in labels else parse_int(target)
            words.append(enc_b(offset, rs2, rs1, f3, OP_B_TYPE))
        elif mnem == "lui":
            rd, imm20 = parse_reg(ops[0]), parse_int(ops[1])
            words.append(enc_u(imm20, rd, OP_U_LUI_TYPE))
        elif mnem == "auipc":
            rd, imm20 = parse_reg(ops[0]), parse_int(ops[1])
            words.append(enc_u(imm20, rd, OP_U_AUIPC_TYPE))
        elif mnem == "jal":
            if len(ops) == 1:
                rd = 1
                target = ops[0].strip()
            else:
                rd = parse_reg(ops[0])
                target = ops[1].strip()
            offset = (labels[target] - cur_pc) if target in labels else parse_int(target)
            words.append(enc_j(offset, rd, OP_J_TYPE))
        elif mnem == "jalr":
            if len(ops) == 1:
                rd, rs1, imm = 1, parse_reg(ops[0]), 0
            elif len(ops) == 2:
                rd = parse_reg(ops[0])
                imm, rs1 = _parse_mem_operand(ops[1])
            else:
                rd, rs1, imm = parse_reg(ops[0]), parse_reg(ops[1]), parse_int(ops[2])
            words.append(enc_i(imm, rs1, 0, rd, OP_I_JALR_TYPE))
        elif mnem == "fence":
            words.append(0x0000000F)
        elif mnem == "ecall":
            words.append(0x00000073)
        elif mnem == "max":
            rd, rs1, rs2 = parse_reg(ops[0]), parse_reg(ops[1]), parse_reg(ops[2])
            words.append(enc_custom0(0, rd=rd, rs1=rs1, rs2=rs2, funct7=0))
        elif mnem == "mac":
            rd, rs1, rs2 = parse_reg(ops[0]), parse_reg(ops[1]), parse_reg(ops[2])
            words.append(enc_custom0(2, rd=rd, rs1=rs1, rs2=rs2, funct7=0))
        elif mnem == "sign":
            rd, rs1 = parse_reg(ops[0]), parse_reg(ops[1])
            rs2 = parse_reg(ops[2]) if len(ops) > 2 else 0
            words.append(enc_custom0(3, rd=rd, rs1=rs1, rs2=rs2, funct7=0))
        elif mnem == "acc_load":
            rs1, rs2 = parse_reg(ops[0]), parse_reg(ops[1])
            rd = parse_reg(ops[2]) if len(ops) > 2 else 0
            f7 = parse_int(ops[3]) if len(ops) > 3 else 0
            words.append(enc_custom0(4, rd=rd, rs1=rs1, rs2=rs2, funct7=f7))
        elif mnem == "acc_exec":
            rd = parse_reg(ops[0])
            rs1 = parse_reg(ops[1]) if len(ops) > 1 else 0
            rs2 = parse_reg(ops[2]) if len(ops) > 2 else 0
            f7 = parse_int(ops[3]) if len(ops) > 3 else 0
            words.append(enc_custom0(5, rd=rd, rs1=rs1, rs2=rs2, funct7=f7))
        else:
            raise ValueError(f"Unknown instruction '{mnem}' in '{ops}'")

    return words


def parse_hex_words(path: Path) -> List[int]:
    words: List[int] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s:
            continue
        words.append(int(s, 16) & MASK32)
    return words


def _parse_hex_or_unknown(token: str) -> Optional[int]:
    lowered = token.strip().lower()
    if "x" in lowered or "z" in lowered:
        return None
    return int(lowered, 16)


def parse_state_out(path: Path) -> Dict[str, object]:
    """Parse STATE_OUT dump generated by top.sv / tb_e2e_core.sv."""
    pc_if: Optional[int] = None
    completion: Optional[int] = None
    regs: Dict[int, Optional[int]] = {}
    mem: Dict[int, Optional[int]] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        parts = raw.strip().split()
        if not parts:
            continue
        tag = parts[0]
        if tag == "PC_IF":
            pc_if = _parse_hex_or_unknown(parts[1])
        elif tag == "COMPLETION":
            completion = _parse_hex_or_unknown(parts[1])
        elif tag == "REG":
            regs[int(parts[1])] = _parse_hex_or_unknown(parts[2])
        elif tag == "MEM":
            mem[int(parts[1])] = _parse_hex_or_unknown(parts[2])
    return {"pc_if": pc_if, "completion": completion, "regs": regs, "mem": mem}
