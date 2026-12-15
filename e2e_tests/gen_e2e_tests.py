#!/usr/bin/env python3
"""
Generate all Tier 1-4 core E2E test programs, DMEM images, expected TXT files,
and full oracle architectural state JSON files under e2e_tests/.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from oracle import (
    NOP_WORD,
    RISCVCoreOracle,
    assemble,
    u32,
)

ROOT_E2E = Path(__file__).resolve().parent
PROGRAMS_DIR = ROOT_E2E / "programs"
DATA_DIR = ROOT_E2E / "data"
EXPECTED_DIR = ROOT_E2E / "expected"

DEFAULT_SENTINEL_ADDR = 63
DEFAULT_SENTINEL_VAL = 0xCAFE0001


@dataclass
class CoreTestSpec:
    test_id: str
    tier: int
    fg: str
    description: str
    asm: str
    dmem_init: Optional[Dict[int, int]] = None
    termination: str = "completion_store"  # or "instruction_count"
    complete_addr: int = DEFAULT_SENTINEL_ADDR
    complete_val: int = DEFAULT_SENTINEL_VAL
    instruction_count: Optional[int] = None
    max_cycles: int = 50
    checked_regs: Sequence[int] = ()
    checked_mem: Sequence[int] = ()
    pad_imem_to_64: bool = False
    append_trailing_nop: bool = True
    negative_control: Optional[str] = None  # None | "timeout" | "mismatch"
    override_expected_mem: Optional[Dict[int, int]] = None


def build_dmem(sparse: Optional[Dict[int, int]]) -> List[int]:
    mem = [0] * 64
    if sparse:
        for addr, val in sparse.items():
            if not (0 <= addr < 64):
                raise ValueError(f"DMEM init address out of range 0..63: {addr}")
            mem[addr] = u32(val)
    return mem


def build_specs() -> List[CoreTestSpec]:
    specs: List[CoreTestSpec] = []

    # =========================================================================
    # TIER 1 — FG3 (5 tests)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T1_FG3_01",
        tier=1,
        fg="FG3",
        description="ISA acc_load(4,3); acc_load(2,5); acc_exec x10 -> 22 & dmem[0]=22",
        asm="""
            addi x1, x0, 4
            addi x2, x0, 3
            addi x3, x0, 2
            addi x4, x0, 5
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG3_02",
        tier=1,
        fg="FG3",
        description="ISA acc_load(5,-4); acc_load(3,2); acc_exec x11 -> 0 (ReLU)",
        asm="""
            addi x1, x0, 5
            addi x2, x0, -4
            addi x3, x0, 3
            addi x4, x0, 2
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x11
            sw x11, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 11],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG3_03",
        tier=1,
        fg="FG3",
        description="ISA acc_load(-6,-5); acc_load(4,-2); acc_exec x12 -> 22",
        asm="""
            addi x1, x0, -6
            addi x2, x0, -5
            addi x3, x0, 4
            addi x4, x0, -2
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x12
            sw x12, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 12],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG3_04",
        tier=1,
        fg="FG3",
        description="ISA 2 consecutive neurons (3,7,4,2)->29 and (9,5,-2,4)->37",
        asm="""
            addi x1, x0, 3
            addi x2, x0, 7
            addi x3, x0, 4
            addi x4, x0, 2
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            addi x1, x0, 9
            addi x2, x0, 5
            addi x3, x0, -2
            addi x4, x0, 4
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x11
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG3_05",
        tier=1,
        fg="FG3",
        description="ISA acc_load x5, x5 (x5=6) x2 -> x10=72; other regs intact",
        asm="""
            addi x5, x0, 6
            addi x6, x0, 11
            addi x7, x0, 22
            addi x8, x0, 33
            acc_load x5, x5
            acc_load x5, x5
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5, 6, 7, 8, 10],
        checked_mem=[0, 63],
    ))

    # =========================================================================
    # TIER 1 — FG4 (5 tests, Unidade 2 coexistence)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T1_FG4_01",
        tier=1,
        fg="FG4",
        description="ISA max positive (10,3)->10 and negative (-5,-12)->-5",
        asm="""
            addi x1, x0, 10
            addi x2, x0, 3
            addi x3, x0, -5
            addi x4, x0, -12
            max x10, x1, x2
            max x11, x3, x4
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG4_02",
        tier=1,
        fg="FG4",
        description="ISA mac: x7=10; mac x7, x5(10), x6(3) -> 40",
        asm="""
            addi x5, x0, 10
            addi x6, x0, 3
            addi x7, x0, 10
            mac x7, x5, x6
            sw x7, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 7],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG4_03",
        tier=1,
        fg="FG4",
        description="ISA sign on +40, -7, 0 -> 1, 0xffffffff, 0",
        asm="""
            addi x1, x0, 40
            addi x2, x0, -7
            addi x3, x0, 0
            sign x10, x1
            sign x11, x2
            sign x12, x3
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12],
        checked_mem=[0, 1, 2, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG4_04",
        tier=1,
        fg="FG4",
        description="Unidade 2 gtktest sequence (x7=0x28, x8=1) with memory store",
        asm="""
            addi x5, x0, 10
            addi x6, x0, 3
            max x7, x5, x6
            mac x7, x5, x6
            sign x8, x7
            sw x7, 0(x0)
            sw x8, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5, 6, 7, 8],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG4_05",
        tier=1,
        fg="FG4",
        description="Chained max(-3,4)->x9=4, mac(x7=100,x9,-5)->x7=80, sign(x7)->x8=1",
        asm="""
            addi x5, x0, -3
            addi x6, x0, 4
            addi x7, x0, 100
            addi x11, x0, -5
            max x9, x5, x6
            mac x7, x9, x11
            sign x8, x7
            sw x9, 0(x0)
            sw x7, 1(x0)
            sw x8, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 7, 8, 9],
        checked_mem=[0, 1, 2, 63],
    ))

    # =========================================================================
    # TIER 1 — FG5 (5 tests, Base RV32I core)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T1_FG5_01",
        tier=1,
        fg="FG5",
        description="RV32I Load/Store word-addressed lw/lh/lhu/lb/lbu/sw/sh/sb roundtrip",
        asm="""
            lw x1, 5(x0)
            sw x1, 10(x0)
            lh x2, 4(x0)
            sh x2, 11(x0)
            lhu x3, 4(x0)
            sh x3, 12(x0)
            lb x4, 3(x0)
            sb x4, 13(x0)
            lbu x5, 3(x0)
            sb x5, 14(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={
            3: 0x00000085,
            4: 0x00008001,
            5: 0x12345678,
        },
        checked_regs=[0, 1, 2, 3, 4, 5],
        checked_mem=[10, 11, 12, 13, 14, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG5_02",
        tier=1,
        fg="FG5",
        description="RV32I R-type ALU ops (add, sub, sll, slt, sltu, xor, srl, sra, or, and)",
        asm="""
            addi x1, x0, 12
            addi x2, x0, 3
            addi x3, x0, -8
            add x4, x1, x2
            sub x5, x2, x1
            sll x6, x1, x2
            slt x7, x3, x1
            sltu x8, x3, x1
            xor x9, x1, x2
            srl x10, x3, x2
            sra x11, x3, x2
            or x12, x1, x2
            and x13, x1, x2
            sw x4, 0(x0)
            sw x5, 1(x0)
            sw x10, 2(x0)
            sw x11, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=list(range(14)),
        checked_mem=[0, 1, 2, 3, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG5_03",
        tier=1,
        fg="FG5",
        description="RV32I I-type ALU ops (addi, slti, sltiu, xori, ori, andi, slli, srli, srai)",
        asm="""
            addi x1, x0, -16
            slti x2, x1, -10
            sltiu x3, x1, 10
            xori x4, x1, 0x0FF
            ori x5, x0, 0x123
            andi x6, x5, 0x0F0
            slli x7, x6, 4
            srli x8, x1, 4
            srai x9, x1, 2
            sw x2, 0(x0)
            sw x3, 1(x0)
            sw x7, 2(x0)
            sw x8, 3(x0)
            sw x9, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=list(range(10)),
        checked_mem=[0, 1, 2, 3, 4, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG5_04",
        tier=1,
        fg="FG5",
        description="RV32I U/J/B ops (lui, auipc, jal, jalr, beq, bne, blt, bge, bltu, bgeu)",
        asm="""
            lui x1, 0x12345
            auipc x2, 1
            addi x3, x0, -5
            addi x4, x0, 5
            addi x15, x0, 0
            beq x3, x3, b1
            addi x15, x0, 999
        b1: bne x3, x4, b2
            addi x15, x0, 999
        b2: blt x3, x4, b3
            addi x15, x0, 999
        b3: bge x4, x3, b4
            addi x15, x0, 999
        b4: bltu x4, x3, b5
            addi x15, x0, 999
        b5: bgeu x3, x4, b6
            addi x15, x0, 999
        b6: jal x5, fn
            addi x10, x0, 42
            j done
        fn: addi x11, x0, 77
            jalr x6, x5, 0
        done:
            sw x1, 0(x0)
            sw x2, 1(x0)
            sw x10, 2(x0)
            sw x11, 3(x0)
            sw x15, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 1, 2, 5, 6, 10, 11, 15],
        checked_mem=[0, 1, 2, 3, 4, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T1_FG5_05",
        tier=1,
        fg="FG5",
        description="RegisterFile x0 hardwiring across ALU, LUI, LOAD, JAL, MAX, ACC_EXEC",
        asm="""
            addi x1, x0, 55
            addi x2, x0, 99
            addi x0, x1, 123
            add x0, x1, x2
            lui x0, 0xABCDE
            lw x0, 0(x0)
            max x0, x1, x2
            acc_load x1, x2
            acc_load x1, x2
            acc_exec x0
            add x10, x0, x0
            sw x0, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={0: 0xDEADBEEF},
        checked_regs=[0, 1, 2, 10],
        checked_mem=[0, 63],
    ))

    # =========================================================================
    # TIER 2 — FG3 (6 boundary tests)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T2_FG3_01",
        tier=2,
        fg="FG3",
        description="+32768 anti-overflow via ISA: (-128,-128,-128,-128) -> 0x00008000",
        asm="""
            addi x1, x0, -128
            acc_load x1, x1
            acc_load x1, x1
            acc_exec x13
            sw x13, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 13],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG3_02",
        tier=2,
        fg="FG3",
        description="acc_exec x0 write protection + subsequent acc_exec x5 operand preservation",
        asm="""
            addi x1, x0, 10
            addi x2, x0, 10
            acc_load x1, x2
            acc_load x1, x2
            acc_exec x0
            acc_exec x5
            sw x0, 0(x0)
            sw x5, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG3_03",
        tier=2,
        fg="FG3",
        description="acc_load with x0 operand (0,127,-128,0)->0 and non-zero rd=15 field",
        asm="""
            addi x15, x0, 777
            addi x1, x0, 127
            addi x2, x0, -128
            acc_load x0, x1, x15
            acc_load x2, x0, x15
            acc_exec x10
            sw x15, 0(x0)
            sw x10, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 15],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG3_04",
        tier=2,
        fg="FG3",
        description="Non-sign-extended upper 24 bits ignored by acc_load",
        asm="""
            li x1, 0x12344ffb
            li x2, 0x56789ffa
            li x3, 0xabcd0000
            acc_load x1, x2
            acc_load x3, x3
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG3_05",
        tier=2,
        fg="FG3",
        description="Unmapped OP_CUSTOM_0 funct3 (001, 110, 111) do not mutate regs or acc",
        asm="""
            addi x1, x0, 4
            addi x2, x0, 3
            addi x3, x0, 2
            addi x4, x0, 5
            addi x10, x0, 55
            acc_load x1, x2
            .insn r 0b0001011, 1, 0, x10, x1, x2
            .insn r 0b0001011, 6, 0, x10, x3, x4
            .insn r 0b0001011, 7, 0, x10, x3, x4
            acc_load x3, x4
            acc_exec x11
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG3_06",
        tier=2,
        fg="FG3",
        description="Non-zero funct7 (0x20) on acc_load and acc_exec decodes cleanly by funct3",
        asm="""
            addi x1, x0, 7
            addi x2, x0, 6
            addi x3, x0, 3
            addi x4, x0, 4
            acc_load x1, x2, x0, 0x20
            acc_load x3, x4, x0, 0x20
            acc_exec x10, x0, x0, 0x20
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10],
        checked_mem=[0, 63],
    ))

    # =========================================================================
    # TIER 2 — FG4 (5 boundary tests)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T2_FG4_01",
        tier=2,
        fg="FG4",
        description="max signed extremes (0x7fffffff, 0x80000000), (-1, -2), (42, 42)",
        asm="""
            lui x1, 0x80000
            addi x2, x1, -1
            addi x3, x0, -1
            addi x4, x0, -2
            addi x5, x0, 42
            max x10, x2, x1
            max x11, x3, x4
            max x12, x5, x5
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12],
        checked_mem=[0, 1, 2, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG4_02",
        tier=2,
        fg="FG4",
        description="mac overflow (0x7fffffff+1*1), negative product (100-50), and mac x0",
        asm="""
            lui x1, 0x80000
            addi x10, x1, -1
            addi x2, x0, 1
            mac x10, x2, x2
            addi x11, x0, 100
            addi x3, x0, -10
            addi x4, x0, 5
            mac x11, x3, x4
            mac x0, x3, x4
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG4_03",
        tier=2,
        fg="FG4",
        description="mac aliasing rd==rs1 and rd==rs2 (3-port read consistency)",
        asm="""
            addi x7, x0, 5
            addi x6, x0, 3
            mac x7, x7, x6
            addi x8, x0, 4
            mac x8, x6, x8
            sw x7, 0(x0)
            sw x8, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 7, 8],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG4_04",
        tier=2,
        fg="FG4",
        description="sign boundaries: 0, 1, -1, 0x80000000, 0x7fffffff",
        asm="""
            addi x1, x0, 0
            addi x2, x0, 1
            addi x3, x0, -1
            lui x4, 0x80000
            addi x5, x4, -1
            sign x10, x1
            sign x11, x2
            sign x12, x3
            sign x13, x4
            sign x14, x5
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12, 13, 14],
        checked_mem=[0, 1, 2, 3, 4, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG4_05",
        tier=2,
        fg="FG4",
        description="Interleaved max/mac/sign between acc_load #1 and acc_load #2 (zero crosstalk)",
        asm="""
            addi x1, x0, 8
            addi x2, x0, 5
            addi x3, x0, -4
            addi x4, x0, -3
            addi x7, x0, 10
            acc_load x1, x2
            max x9, x1, x3
            mac x7, x9, x2
            sign x8, x3
            acc_load x3, x4
            acc_exec x10
            sw x7, 0(x0)
            sw x8, 1(x0)
            sw x9, 2(x0)
            sw x10, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 7, 8, 9, 10],
        checked_mem=[0, 1, 2, 3, 63],
    ))

    # =========================================================================
    # TIER 2 — FG5 (5 boundary tests)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T2_FG5_01",
        tier=2,
        fg="FG5",
        description="DataMemory bounds dmem[0] and dmem[63] roundtrip (sentinel at dmem[62])",
        asm="""
            li x1, 0x11223344
            li x2, 0x55667788
            sw x1, 0(x0)
            sw x2, 63(x0)
            lw x10, 0(x0)
            lw x11, 63(x0)
            li x31, 0xCAFE0001
            sw x31, 62(x0)
        """,
        complete_addr=62,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 62, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG5_02",
        tier=2,
        fg="FG5",
        description="InstructionMemory top word PC=0xFC (word 63) executed via jal + jalr return",
        asm="""
            jal x1, top_word
            addi x10, x1, 100
            li x31, 0xCAFE0001
            sw x31, 63(x0)
            j end_pad
            .org 0xFC
        top_word:
            jalr x0, x1, 0
        end_pad:
        """,
        checked_regs=[0, 1, 10],
        checked_mem=[63],
        pad_imem_to_64=True,
        append_trailing_nop=False,
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG5_03",
        tier=2,
        fg="FG5",
        description="Sub-word lb/lbu/lh/lhu/sb/sh on 0x80008080 and 0x12345678",
        asm="""
            lb x1, 0(x0)
            lbu x2, 0(x0)
            lh x3, 0(x0)
            lhu x4, 0(x0)
            lb x5, 1(x0)
            lh x6, 1(x0)
            sb x1, 10(x0)
            sh x3, 11(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={
            0: 0x80008080,
            1: 0x12345678,
        },
        checked_regs=[0, 1, 2, 3, 4, 5, 6],
        checked_mem=[10, 11, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG5_04",
        tier=2,
        fg="FG5",
        description="Shift & compare corners: sra(0x80000000,31), srl, sll, slt vs sltu",
        asm="""
            lui x1, 0x80000
            addi x2, x0, 31
            addi x3, x0, 1
            sra x10, x1, x2
            srl x11, x1, x2
            sll x12, x3, x2
            slt x13, x1, x3
            sltu x14, x1, x3
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12, 13, 14],
        checked_mem=[0, 1, 2, 3, 4, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG5_05",
        tier=2,
        fg="FG5",
        description="fence, ecall, illegal 0x00000000 act as architectural NOPs without error",
        asm="""
            addi x1, x0, 42
            fence
            ecall
            .word 0x00000000
            addi x2, x1, 8
            sw x2, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 1, 2],
        checked_mem=[0, 63],
    ))

    # =========================================================================
    # TIER 2 — FG6 Negative Controls (2 negative-control tests)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T2_FG6_03_NEG",
        tier=2,
        fg="FG6",
        description="Negative control: unreachable sentinel store causes timeout failure",
        asm="""
            addi x1, x0, 10
            addi x2, x0, 20
            add x3, x1, x2
            sw x3, 0(x0)
        """,
        complete_addr=63,
        complete_val=0xCAFEBEEF,
        max_cycles=10,
        pad_imem_to_64=True,
        append_trailing_nop=False,
        negative_control="timeout",
    ))

    specs.append(CoreTestSpec(
        test_id="T2_FG6_04_NEG",
        tier=2,
        fg="FG6",
        description="Negative control: deliberately wrong expected memory causes MISMATCH failure",
        asm="""
            addi x1, x0, 4
            addi x2, x0, 3
            addi x3, x0, 2
            addi x4, x0, 5
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            sw x10, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10],
        checked_mem=[0, 63],
        negative_control="mismatch",
        override_expected_mem={0: 0x00000063},
    ))

    # =========================================================================
    # TIER 3 — Pairwise Cross-Feature Combinations (T3_P01 .. T3_P10)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T3_P01",
        tier=3,
        fg="FG3xFG5",
        description="D1(ALU) x D5(U3): addi/sub/srai -> acc_load/acc_exec -> ALU post-op",
        asm="""
            addi x1, x0, 10
            addi x2, x0, 2
            sub x3, x1, x2
            addi x4, x0, -16
            srai x5, x4, 2
            addi x6, x0, 5
            acc_load x3, x5
            acc_load x1, x6
            acc_exec x10
            addi x11, x10, 100
            sub x12, x10, x1
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12],
        checked_mem=[0, 1, 2, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P02",
        tier=3,
        fg="FG3xFG5",
        description="D2(Mem) x D5(U3): dmem[10..13] lw/lb -> acc_load/acc_exec -> sw/lw",
        asm="""
            lw x1, 10(x0)
            lb x2, 11(x0)
            lw x3, 12(x0)
            lw x4, 13(x0)
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            sw x10, 0(x0)
            lw x11, 0(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={
            10: 0xFFFFFFFF,  # -1
            11: 0x00000080,  # lb -> -128
            12: 4,
            13: 5,
        },
        checked_regs=[0, 1, 2, 3, 4, 10, 11],
        checked_mem=[0, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P03",
        tier=3,
        fg="FG3xFG5",
        description="D3(Branch/JAL) x D5(U3): beq between acc_load #1 & #2 skips poison",
        asm="""
            addi x1, x0, 6
            addi x2, x0, 7
            addi x3, x0, 4
            addi x4, x0, 5
            addi x5, x0, 99
            acc_load x1, x2
            beq x1, x1, safe
            acc_load x5, x5
        safe:
            acc_load x3, x4
            acc_exec x10
            addi x6, x0, 50
            blt x6, x10, ok
            addi x11, x0, -1
            j store
        ok:
            addi x11, x0, 1
        store:
            sw x10, 0(x0)
            sw x11, 1(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11],
        checked_mem=[0, 1, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P04",
        tier=3,
        fg="FG3xFG4",
        description="D4(U2) x D5(U3): max/sign interleaved with acc_load, then mac/max on acc_exec",
        asm="""
            addi x1, x0, 9
            addi x2, x0, 4
            addi x3, x0, -3
            addi x4, x0, 6
            addi x7, x0, 10
            acc_load x1, x2
            max x5, x1, x3
            sign x6, x3
            acc_load x3, x4
            acc_exec x10
            mac x7, x10, x2
            max x11, x7, x5
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x10, 2(x0)
            sw x7, 3(x0)
            sw x11, 4(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5, 6, 7, 10, 11],
        checked_mem=[0, 1, 2, 3, 4, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P05",
        tier=3,
        fg="FG4xFG5",
        description="D1(ALU) x D4(U2): sub/srai negatives -> max, mac, sign -> xor/add",
        asm="""
            addi x1, x0, 3
            addi x2, x0, 19
            sub x3, x1, x2
            srai x4, x3, 1
            max x5, x3, x4
            addi x6, x0, 100
            mac x6, x5, x1
            sign x7, x6
            xor x8, x6, x7
            add x9, x8, x5
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x7, 2(x0)
            sw x9, 3(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5, 6, 7, 8, 9],
        checked_mem=[0, 1, 2, 3, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P06",
        tier=3,
        fg="FG4xFG5",
        description="D2(Mem) x D4(U2): lw operands from dmem[0..3] -> mac + max + sign -> sw",
        asm="""
            lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            addi x10, x0, 0
            mac x10, x1, x2
            mac x10, x3, x4
            max x11, x1, x3
            sign x12, x10
            sw x10, 10(x0)
            sw x11, 11(x0)
            sw x12, 12(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={0: 7, 1: -3, 2: 5, 3: 4},
        checked_regs=[0, 10, 11, 12],
        checked_mem=[10, 11, 12, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P07",
        tier=3,
        fg="FG4xFG5",
        description="D3(Branch) x D4(U2): sign and max results drive beq/blt/bge control flow",
        asm="""
            addi x1, x0, -15
            addi x2, x0, 4
            addi x3, x0, 1
            addi x4, x0, -1
            sign x5, x1
            bne x5, x4, fail
            max x6, x1, x2
            blt x6, x3, fail
            bge x6, x2, pass
        fail:
            addi x10, x0, 0
            j end
        pass:
            addi x10, x0, 1
        end:
            sw x5, 0(x0)
            sw x6, 1(x0)
            sw x10, 2(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 5, 6, 10],
        checked_mem=[0, 1, 2, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P08",
        tier=3,
        fg="FG5",
        description="D1(ALU) x D2(Mem): dynamic word-index pointer arithmetic with sw/lw/sh/lh/sb/lb",
        asm="""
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
        """,
        checked_regs=[0, 10, 11, 12],
        checked_mem=[10, 11, 13, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P09",
        tier=3,
        fg="FG3xFG5",
        description="D1xD2xD3xD5: 3-iter loop over dmem[0..11] -> acc -> dmem[20..22] (<50 cyc)",
        asm="""
            addi x1, x0, 0
            addi x2, x0, 20
            addi x3, x0, 23
        loop:
            lw x10, 0(x1)
            lw x11, 1(x1)
            lw x12, 2(x1)
            lw x13, 3(x1)
            acc_load x10, x11
            acc_load x12, x13
            acc_exec x14
            sw x14, 0(x2)
            addi x1, x1, 4
            addi x2, x2, 1
            bne x2, x3, loop
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={
            0: 4, 1: 3, 2: 2, 3: 5,                 # 22
            4: 5, 5: u32(-4), 6: 3, 7: 2,            # 0
            8: u32(-128), 9: u32(-128), 10: u32(-128), 11: u32(-128),  # 32768
        },
        checked_regs=[0, 1, 2, 14],
        checked_mem=[20, 21, 22, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T3_P10",
        tier=3,
        fg="FG3xFG4xFG5",
        description="All-5 Stress: x0 prot, rd==rs1 mac, jal/jalr subroutine with acc, max/sign",
        asm="""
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
        """,
        checked_regs=[0, 14, 20, 21, 22],
        checked_mem=[0, 1, 2, 3, 63],
    ))

    # =========================================================================
    # TIER 4 — Real-World Application Scenarios (T4_APP_01 .. T4_APP_07)
    # =========================================================================
    specs.append(CoreTestSpec(
        test_id="T4_APP_01",
        tier=4,
        fg="FG3xFG4xFG5",
        description="T4_APP_01: 2-Layer 2-2-1 MLP Classifier (2 test points sharing weights + sign threshold)",
        asm="""
            addi x1, x0, 2
            addi x2, x0, -3
            addi x3, x0, -1
            addi x4, x0, 4
            addi x5, x0, 3
            addi x6, x0, -5
            addi x7, x0, -100
            addi x10, x0, 10
            addi x11, x0, -8
            acc_load x10, x1
            acc_load x11, x2
            acc_exec x12
            acc_load x10, x3
            acc_load x11, x4
            acc_exec x13
            acc_load x12, x5
            acc_load x13, x6
            acc_exec x14
            add x15, x14, x7
            sign x16, x15
            sw x14, 10(x0)
            sw x16, 11(x0)
            addi x10, x0, -5
            addi x11, x0, -5
            acc_load x10, x1
            acc_load x11, x2
            acc_exec x12
            acc_load x10, x3
            acc_load x11, x4
            acc_exec x13
            acc_load x12, x5
            acc_load x13, x6
            acc_exec x14
            add x15, x14, x7
            sign x16, x15
            sw x14, 12(x0)
            sw x16, 13(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 14, 16],
        checked_mem=[10, 11, 12, 13, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_02",
        tier=4,
        fg="FG3xFG4xFG5",
        description="T4_APP_02: 4-Input Cascaded Neuron + Biased ReLU via max(sum+bias, x0)",
        asm="""
            lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            lw x5, 4(x0)
            lw x6, 5(x0)
            lw x7, 6(x0)
            lw x8, 7(x0)
            acc_load x1, x2
            acc_load x3, x4
            acc_exec x10
            acc_load x5, x6
            acc_load x7, x8
            acc_exec x11
            add x12, x10, x11
            addi x13, x12, -50
            max x14, x13, x0
            addi x15, x12, -10
            max x16, x15, x0
            sw x14, 10(x0)
            sw x16, 11(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={0: 6, 1: 4, 2: 3, 3: 5, 4: 2, 5: 7, 6: u32(-3), 7: 4},
        checked_regs=[0, 10, 11, 12, 14, 16],
        checked_mem=[10, 11, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_03",
        tier=4,
        fg="FG3xFG4xFG5",
        description="T4_APP_03: 1D [+1, -1] Edge/Contrast Detector + Max-Pooling",
        asm="""
            lw x1, 0(x0)
            lw x2, 1(x0)
            lw x3, 2(x0)
            lw x4, 3(x0)
            addi x5, x0, 1
            addi x6, x0, -1
            acc_load x1, x6
            acc_load x2, x5
            acc_exec x10
            acc_load x2, x6
            acc_load x3, x5
            acc_exec x11
            acc_load x3, x6
            acc_load x4, x5
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            sw x10, 10(x0)
            sw x11, 11(x0)
            sw x12, 12(x0)
            sw x13, 13(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={0: 10, 1: 80, 2: 75, 3: 15},
        checked_regs=[0, 10, 11, 12, 13],
        checked_mem=[10, 11, 12, 13, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_04",
        tier=4,
        fg="FG4xFG5",
        description="T4_APP_04: Loop-Based ReLU Gain & Offset Denoising Filter y=max(0, 2s-10)",
        asm="""
            addi x1, x0, 0
            addi x2, x0, 10
            addi x3, x0, 14
        loop_denoise:
            lw x5, 0(x1)
            slli x6, x5, 1
            addi x6, x6, -10
            max x7, x6, x0
            sw x7, 0(x2)
            addi x1, x1, 1
            addi x2, x2, 1
            bne x2, x3, loop_denoise
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={0: u32(-25), 1: 18, 2: u32(-100), 3: 64},
        checked_regs=[0, 1, 2],
        checked_mem=[10, 11, 12, 13, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_05",
        tier=4,
        fg="FG3xFG4xFG5",
        description="T4_APP_05: 3-Class Linear Scorer & Winner-Take-All Argmax",
        asm="""
            addi x1, x0, 12
            addi x2, x0, -5
            addi x3, x0, 3
            addi x4, x0, 4
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x10
            addi x3, x0, 5
            addi x4, x0, -6
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x11
            addi x3, x0, -2
            addi x4, x0, -3
            acc_load x1, x3
            acc_load x2, x4
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            beq x13, x10, c0
            beq x13, x11, c1
            addi x14, x0, 2
            j save_cls
        c0: addi x14, x0, 0
            j save_cls
        c1: addi x14, x0, 1
        save_cls:
            sw x13, 10(x0)
            sw x14, 11(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12, 13, 14],
        checked_mem=[10, 11, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_06",
        tier=4,
        fg="FG3xFG4xFG5",
        description="T4_APP_06: Hybrid Saturation & Peak-Scaled Inference (+32768 + max + mac + sign)",
        asm="""
            addi x1, x0, -128
            addi x2, x0, 127
            addi x3, x0, 10
            acc_load x1, x1
            acc_load x1, x1
            acc_exec x10
            acc_load x2, x2
            acc_load x2, x2
            acc_exec x11
            acc_load x1, x2
            acc_load x3, x3
            acc_exec x12
            max x13, x10, x11
            max x13, x13, x12
            addi x14, x0, 0
            addi x4, x0, 2
            mac x14, x13, x4
            sign x15, x14
            sw x10, 0(x0)
            sw x11, 1(x0)
            sw x12, 2(x0)
            sw x13, 3(x0)
            sw x14, 4(x0)
            sw x15, 5(x0)
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        checked_regs=[0, 10, 11, 12, 13, 14, 15],
        checked_mem=[0, 1, 2, 3, 4, 5, 63],
    ))

    specs.append(CoreTestSpec(
        test_id="T4_APP_07",
        tier=4,
        fg="FG3xFG5",
        description="T4_APP_07: Sustained 8-Neuron Looped Batch Inference (>50 cycles, +MAX_CYCLES=200)",
        asm="""
            addi x1, x0, 0
            addi x2, x0, 32
            addi x3, x0, 40
        loop_8n:
            lw x10, 0(x1)
            lw x11, 1(x1)
            lw x12, 2(x1)
            lw x13, 3(x1)
            acc_load x10, x11
            acc_load x12, x13
            acc_exec x14
            sw x14, 0(x2)
            addi x1, x1, 4
            addi x2, x2, 1
            bne x2, x3, loop_8n
            li x31, 0xCAFE0001
            sw x31, 63(x0)
        """,
        dmem_init={
            0: 4, 1: 3, 2: 2, 3: 5,                      # 22
            4: 5, 5: u32(-4), 6: 3, 7: 2,                 # 0
            8: u32(-6), 9: u32(-5), 10: 4, 11: u32(-2),   # 22
            12: u32(-128), 13: u32(-128), 14: u32(-128), 15: u32(-128),  # 32768
            16: 127, 17: 127, 18: 127, 19: 127,           # 32258
            20: u32(-128), 21: 127, 22: u32(-128), 23: 127,  # 0
            24: 10, 25: 5, 26: u32(-10), 27: 5,           # 0
            28: 12, 29: 10, 30: 7, 31: 8,                 # 176
        },
        max_cycles=200,
        checked_regs=[0, 1, 2, 3, 14],
        checked_mem=[32, 33, 34, 35, 36, 37, 38, 39, 63],
    ))

    return specs


def generate_all() -> List[Dict[str, object]]:
    PROGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)

    specs = build_specs()
    manifest: List[Dict[str, object]] = []

    for spec in specs:
        words = assemble(spec.asm)
        if spec.append_trailing_nop:
            words.append(NOP_WORD)
        if spec.pad_imem_to_64:
            if len(words) > 64:
                raise ValueError(f"{spec.test_id}: IMEM exceeds 64 words before padding: {len(words)}")
            words.extend([NOP_WORD] * (64 - len(words)))

        if len(words) > 64:
            raise AssertionError(f"{spec.test_id}: IMEM length {len(words)} exceeds 64 words")

        dmem = build_dmem(spec.dmem_init)
        oracle = RISCVCoreOracle(words, dmem)

        expected_cycles: int
        if spec.negative_control == "timeout":
            timed_out = False
            try:
                oracle.run_until_complete(spec.complete_addr, spec.complete_val, max_cycles=spec.max_cycles)
            except TimeoutError:
                timed_out = True
            if not timed_out:
                raise AssertionError(f"{spec.test_id}: negative control failed to time out")
            expected_cycles = spec.max_cycles
        elif spec.termination == "completion_store":
            expected_cycles = oracle.run_until_complete(
                spec.complete_addr, spec.complete_val, max_cycles=spec.max_cycles
            )
            if spec.test_id == "T4_APP_07":
                if not (50 < expected_cycles < 200):
                    raise AssertionError(
                        f"{spec.test_id}: expected 50 < cycles < 200, got {expected_cycles}"
                    )
            else:
                if expected_cycles >= 50:
                    raise AssertionError(
                        f"{spec.test_id}: expected cycles < 50, got {expected_cycles}"
                    )
        else:
            assert spec.instruction_count is not None
            expected_cycles = oracle.run_instruction_count(spec.instruction_count)

        # Write .s and .txt (IMEM)
        s_path = PROGRAMS_DIR / f"{spec.test_id}.s"
        s_path.write_text(spec.asm.strip() + "\n", encoding="utf-8")

        imem_path = PROGRAMS_DIR / f"{spec.test_id}.txt"
        imem_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")

        # Write _dmem.txt (64-word zero-padded)
        dmem_path = DATA_DIR / f"{spec.test_id}_dmem.txt"
        dmem_path.write_text("\n".join(f"{w:08x}" for w in dmem) + "\n", encoding="utf-8")

        # Write .expected.txt
        exp_lines: List[str] = []
        for reg_idx in spec.checked_regs:
            exp_lines.append(f"REGISTER {reg_idx} {oracle.regs[reg_idx]:08x}")
        for mem_idx in spec.checked_mem:
            val = (
                u32(spec.override_expected_mem[mem_idx])
                if (spec.override_expected_mem and mem_idx in spec.override_expected_mem)
                else oracle.dmem[mem_idx]
            )
            exp_lines.append(f"MEMORY {mem_idx} {val:08x}")
        if spec.termination == "completion_store":
            exp_lines.append(f"COMPLETE {spec.complete_addr} {u32(spec.complete_val):08x}")

        exp_txt_path = EXPECTED_DIR / f"{spec.test_id}.expected.txt"
        exp_txt_path.write_text("\n".join(exp_lines) + "\n", encoding="utf-8")

        # Write .expected.json
        entry = {
            "test_id": spec.test_id,
            "tier": spec.tier,
            "fg": spec.fg,
            "description": spec.description,
            "termination": spec.termination,
            "complete_addr": spec.complete_addr,
            "complete_val": f"{u32(spec.complete_val):08x}",
            "instruction_count": spec.instruction_count,
            "expected_cycles": expected_cycles,
            "max_cycles": spec.max_cycles,
            "imem_len": len(words),
            "pc_if": f"{oracle.pc:08x}",
            "checked_regs": list(spec.checked_regs),
            "checked_mem": list(spec.checked_mem),
            "regs": [f"{r:08x}" for r in oracle.regs],
            "dmem": [f"{m:08x}" for m in oracle.dmem],
            "negative_control": spec.negative_control,
            "imem_path": f"e2e_tests/programs/{spec.test_id}.txt",
            "dmem_path": f"e2e_tests/data/{spec.test_id}_dmem.txt",
            "expected_txt_path": f"e2e_tests/expected/{spec.test_id}.expected.txt",
        }
        exp_json_path = EXPECTED_DIR / f"{spec.test_id}.expected.json"
        exp_json_path.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")

        manifest.append(entry)

    manifest_path = EXPECTED_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    manifest = generate_all()
    print(f"Generated {len(manifest)} E2E core tests across Tiers 1-4.")
    for item in manifest:
        neg = f" [NEG:{item['negative_control']}]" if item["negative_control"] else ""
        print(
            f"  {item['test_id']:15s} tier={item['tier']} fg={item['fg']:11s} "
            f"imem={item['imem_len']:2d}/64 cycles={item['expected_cycles']:3d}/{item['max_cycles']:<3d}{neg}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
