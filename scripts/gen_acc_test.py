#!/usr/bin/env python3
"""Generator and behavioral verifier for the RV32I + NeuronAccelerator test program.

Generates:
  - acc_test.s                      Annotated RV32I + OP_CUSTOM_0 assembly
  - acc_test.txt                    Machine code hex (37 words, <= 40 limit)
  - expected/acc_test_expected.txt  Expected REGISTER, MEMORY, and COMPLETE records
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path


OP_IMM = 0b0010011
OP_STORE = 0b0100011
OP_CUSTOM_0 = 0b0001011

FUNCT3_ADDI = 0b000
FUNCT3_SW = 0b010
FUNCT3_ACC_LOAD = 0b100
FUNCT3_ACC_EXEC = 0b101

MAX_INSTRUCTIONS = 40
MAX_SIM_CYCLES = 50
SENTINEL_ADDR = 5
SENTINEL_VAL = 1


@dataclass(frozen=True)
class Instruction:
    pc: int
    op: str
    args: tuple[int, ...]
    asm: str
    word: int
    comment: str


def _check_reg(reg: int, name: str) -> None:
    if not (0 <= reg <= 31):
        raise ValueError(f"{name} out of range [0, 31]: {reg}")


def _check_imm12(imm: int, name: str) -> None:
    if not (-2048 <= imm <= 2047):
        raise ValueError(f"{name} out of 12-bit signed range [-2048, 2047]: {imm}")


def encode_addi(rd: int, rs1: int, imm: int) -> int:
    _check_reg(rd, "rd")
    _check_reg(rs1, "rs1")
    _check_imm12(imm, "imm")
    return (
        ((imm & 0xFFF) << 20) | (rs1 << 15) | (FUNCT3_ADDI << 12) | (rd << 7) | OP_IMM
    )


def encode_sw(rs2: int, offset: int, rs1: int) -> int:
    _check_reg(rs2, "rs2")
    _check_reg(rs1, "rs1")
    _check_imm12(offset, "offset")
    imm11_5 = (offset >> 5) & 0x7F
    imm4_0 = offset & 0x1F
    return (
        (imm11_5 << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (FUNCT3_SW << 12)
        | (imm4_0 << 7)
        | OP_STORE
    )


def encode_custom0(funct7: int, rs2: int, rs1: int, funct3: int, rd: int) -> int:
    if not (0 <= funct7 <= 0x7F):
        raise ValueError(f"funct7 out of range [0, 127]: {funct7}")
    if not (0 <= funct3 <= 0x7):
        raise ValueError(f"funct3 out of range [0, 7]: {funct3}")
    _check_reg(rs2, "rs2")
    _check_reg(rs1, "rs1")
    _check_reg(rd, "rd")
    return (
        (funct7 << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (funct3 << 12)
        | (rd << 7)
        | OP_CUSTOM_0
    )


def encode_acc_load(rs1: int, rs2: int) -> int:
    return encode_custom0(funct7=0, rs2=rs2, rs1=rs1, funct3=FUNCT3_ACC_LOAD, rd=0)


def encode_acc_exec(rd: int) -> int:
    return encode_custom0(funct7=0, rs2=0, rs1=0, funct3=FUNCT3_ACC_EXEC, rd=rd)


def to_s8(val: int) -> int:
    byte = val & 0xFF
    return byte - 0x100 if (byte & 0x80) else byte


def to_u32(val: int) -> int:
    return val & 0xFFFFFFFF


def build_program() -> list[Instruction]:
    """Construct the 37-instruction integrated test program."""
    specs: list[tuple[str, tuple[int, ...], str, int, str]] = []

    def add_addi(rd: int, rs1: int, imm: int, comment: str) -> None:
        specs.append(
            (
                "addi",
                (rd, rs1, imm),
                f"addi x{rd}, x{rs1}, {imm}",
                encode_addi(rd, rs1, imm),
                comment,
            )
        )

    def add_sw(rs2: int, offset: int, rs1: int, comment: str) -> None:
        specs.append(
            (
                "sw",
                (rs2, offset, rs1),
                f"sw x{rs2}, {offset}(x{rs1})",
                encode_sw(rs2, offset, rs1),
                comment,
            )
        )

    def add_acc_load(rs1: int, rs2: int, comment: str) -> None:
        asm = f".insn r 0b0001011, 4, 0, x0, x{rs1}, x{rs2}"
        specs.append(("acc_load", (rs1, rs2), asm, encode_acc_load(rs1, rs2), comment))

    def add_acc_exec(rd: int, comment: str) -> None:
        asm = f".insn r 0b0001011, 5, 0, x{rd}, x0, x0"
        specs.append(("acc_exec", (rd,), asm, encode_acc_exec(rd), comment))

    # Neuron 1: (x1=4, w1=3, x2=2, w2=5) -> x10 = 22, dmem[0] = 22
    add_addi(1, 0, 4, "N1: x1 = 4")
    add_addi(2, 0, 3, "N1: w1 = 3")
    add_acc_load(1, 2, "N1: acc_load (4, 3), load_idx: 0->1")
    add_addi(3, 0, 2, "N1: x2 = 2")
    add_addi(4, 0, 5, "N1: w2 = 5")
    add_acc_load(3, 4, "N1: acc_load (2, 5), load_idx: 1->0")
    add_acc_exec(10, "N1: acc_exec x10 = max(0, 4*3 + 2*5) = 22")
    add_sw(10, 0, 0, "dmem[0] = x10 (22)")

    # Neuron 2: (x1=5, w1=-4, x2=3, w2=2) -> x11 = 0 (ReLU clamp), dmem[1] = 0
    add_addi(1, 0, 5, "N2: x1 = 5")
    add_addi(2, 0, -4, "N2: w1 = -4 (0xfffffffc)")
    add_acc_load(1, 2, "N2: acc_load (5, -4), load_idx: 0->1")
    add_addi(3, 0, 3, "N2: x2 = 3")
    add_addi(4, 0, 2, "N2: w2 = 2")
    add_acc_load(3, 4, "N2: acc_load (3, 2), load_idx: 1->0")
    add_acc_exec(11, "N2: acc_exec x11 = max(0, -20 + 6) = 0")
    add_sw(11, 1, 0, "dmem[1] = x11 (0)")

    # Neuron 3: (x1=-6, w1=-5, x2=4, w2=-2) -> x12 = 22, dmem[2] = 22
    add_addi(1, 0, -6, "N3: x1 = -6 (0xfffffffa)")
    add_addi(2, 0, -5, "N3: w1 = -5 (0xfffffffb)")
    add_acc_load(1, 2, "N3: acc_load (-6, -5), load_idx: 0->1")
    add_addi(3, 0, 4, "N3: x2 = 4")
    add_addi(4, 0, -2, "N3: w2 = -2 (0xfffffffe)")
    add_acc_load(3, 4, "N3: acc_load (4, -2), load_idx: 1->0")
    add_acc_exec(12, "N3: acc_exec x12 = max(0, 30 - 8) = 22")
    add_sw(12, 2, 0, "dmem[2] = x12 (22)")

    # Neuron 4: (x1=-128, w1=-128, x2=-128, w2=-128) -> x13 = 32768 (anti-overflow), dmem[3] = 32768
    add_addi(1, 0, -128, "N4: x1 = -128 (0xffffff80)")
    add_acc_load(1, 1, "N4: acc_load (-128, -128), load_idx: 0->1")
    add_acc_load(1, 1, "N4: acc_load (-128, -128), load_idx: 1->0")
    add_acc_exec(13, "N4: acc_exec x13 = max(0, 16384 + 16384) = 32768 (0x8000)")
    add_sw(13, 3, 0, "dmem[3] = x13 (32768)")

    # Neuron 5: (x1=0, w1=127, x2=-128, w2=0) -> x14 = 0, dmem[4] = 0
    add_addi(2, 0, 127, "N5: w1 = 127 (0x7f)")
    add_acc_load(0, 2, "N5: acc_load (0, 127), load_idx: 0->1")
    add_addi(1, 0, -128, "N5: x2 = -128 (0xffffff80)")
    add_acc_load(1, 0, "N5: acc_load (-128, 0), load_idx: 1->0")
    add_acc_exec(14, "N5: acc_exec x14 = max(0, 0 + 0) = 0")
    add_sw(14, 4, 0, "dmem[4] = x14 (0)")

    # Sentinel store for top.sv completion_store termination
    add_addi(15, 0, SENTINEL_VAL, "Sentinel value 1")
    add_sw(15, SENTINEL_ADDR, 0, "dmem[5] = 1 -> COMPLETE 5 00000001")

    return [
        Instruction(pc=idx * 4, op=op, args=args, asm=asm, word=word, comment=comment)
        for idx, (op, args, asm, word, comment) in enumerate(specs)
    ]


def simulate_program(instructions: list[Instruction]) -> dict[str, object]:
    """Behavioral single-cycle RV32I + NeuronAcceleratorUnit simulator."""
    if len(instructions) > MAX_INSTRUCTIONS:
        raise AssertionError(
            f"Program has {len(instructions)} instructions (limit <= {MAX_INSTRUCTIONS})"
        )

    regs = [0] * 32
    dmem = [0] * 64
    # Mirror Data_Memory_Load.txt pre-load on dmem[0..5] to verify overwrite of nonzero initial values
    for i in range(6):
        dmem[i] = i + 1

    x1_reg = 0
    w1_reg = 0
    x2_reg = 0
    w2_reg = 0
    load_idx = 0

    cycles = 0
    completion_cycle = None

    for instr in instructions:
        cycles += 1
        if instr.op == "addi":
            rd, rs1, imm = instr.args
            if rd != 0:
                regs[rd] = to_u32(regs[rs1] + imm)
        elif instr.op == "sw":
            rs2, offset, rs1 = instr.args
            addr = (regs[rs1] + offset) & 0xFFFFFFFF
            if not (0 <= addr < len(dmem)):
                raise AssertionError(f"Data memory word address out of range: {addr}")
            dmem[addr] = regs[rs2]
            if addr == SENTINEL_ADDR and dmem[addr] == SENTINEL_VAL:
                completion_cycle = cycles
        elif instr.op == "acc_load":
            rs1, rs2 = instr.args
            if load_idx == 0:
                x1_reg = to_s8(regs[rs1])
                w1_reg = to_s8(regs[rs2])
            else:
                x2_reg = to_s8(regs[rs1])
                w2_reg = to_s8(regs[rs2])
            load_idx ^= 1
        elif instr.op == "acc_exec":
            (rd,) = instr.args
            acc_sum = (x1_reg * w1_reg) + (x2_reg * w2_reg)
            acc_y = acc_sum if acc_sum > 0 else 0
            if rd != 0:
                regs[rd] = to_u32(acc_y)
            load_idx = 0
        else:
            raise AssertionError(f"Unsupported op in simulator: {instr.op}")

    if completion_cycle is None or completion_cycle >= MAX_SIM_CYCLES:
        raise AssertionError(
            f"Invalid completion cycle {completion_cycle} (must be < {MAX_SIM_CYCLES})"
        )

    expected_neurons = [22, 0, 22, 32768, 0]
    assert regs[0] == 0, f"x0 corrupted: {regs[0]}"
    assert [regs[10 + i] for i in range(5)] == expected_neurons, (
        f"Unexpected x10..x14: {[regs[10 + i] for i in range(5)]}"
    )
    assert regs[15] == SENTINEL_VAL, f"Unexpected x15: {regs[15]}"
    assert dmem[0:5] == expected_neurons, f"Unexpected dmem[0..4]: {dmem[0:5]}"
    assert dmem[SENTINEL_ADDR] == SENTINEL_VAL, (
        f"Unexpected dmem[5]: {dmem[SENTINEL_ADDR]}"
    )

    return {
        "instructions": len(instructions),
        "cycles": completion_cycle,
        "regs": regs,
        "dmem": dmem,
    }


def render_asm(instructions: list[Instruction]) -> str:
    lines = [
        "# acc_test.s — Integrated RV32I + OP_CUSTOM_0 Neural Accelerator Test Program",
        "# Generated by scripts/gen_acc_test.py (do not edit manually).",
        f"# Total instructions: {len(instructions)} (limit <= {MAX_INSTRUCTIONS}, cycles < {MAX_SIM_CYCLES})",
        "# Encoding: acc_load rs1, rs2 -> .insn r 0b0001011, 4, 0, x0, rs1, rs2",
        "#           acc_exec rd       -> .insn r 0b0001011, 5, 0, rd, x0, x0",
        "# Word-addressed DataMemory: sw rd, k(x0) writes dmem[k]",
        "",
    ]
    for instr in instructions:
        lines.append(
            f"    {instr.asm:<40s} # [0x{instr.pc:02x}] {instr.word:08x} | {instr.comment}"
        )
    return "\n".join(lines) + "\n"


def render_hex(instructions: list[Instruction]) -> str:
    return "\n".join(f"{instr.word:08x}" for instr in instructions) + "\n"


def render_expected(sim_result: dict[str, object]) -> str:
    regs: list[int] = sim_result["regs"]  # pyright: ignore[reportAssignmentType]
    dmem: list[int] = sim_result["dmem"]  # pyright: ignore[reportAssignmentType]
    lines = [
        f"REGISTER 0 {regs[0]:08x}",
        f"REGISTER 10 {regs[10]:08x}",
        f"REGISTER 11 {regs[11]:08x}",
        f"REGISTER 12 {regs[12]:08x}",
        f"REGISTER 13 {regs[13]:08x}",
        f"REGISTER 14 {regs[14]:08x}",
        f"REGISTER 15 {regs[15]:08x}",
        f"MEMORY 0 {dmem[0]:08x}",
        f"MEMORY 1 {dmem[1]:08x}",
        f"MEMORY 2 {dmem[2]:08x}",
        f"MEMORY 3 {dmem[3]:08x}",
        f"MEMORY 4 {dmem[4]:08x}",
        f"MEMORY 5 {dmem[5]:08x}",
        f"COMPLETE {SENTINEL_ADDR} {SENTINEL_VAL:08x}",
    ]
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Generate and validate acc_test.s, acc_test.txt, and expected/acc_test_expected.txt."
    )
    _ = parser.add_argument(
        "--out-dir",
        type=Path,
        default=default_root,
        help=f"Base output directory (default: {default_root})",
    )
    _ = parser.add_argument(
        "--asm",
        type=Path,
        default=None,
        help="Override output path for acc_test.s",
    )
    _ = parser.add_argument(
        "--hex",
        type=Path,
        default=None,
        help="Override output path for acc_test.txt",
    )
    _ = parser.add_argument(
        "--expected",
        type=Path,
        default=None,
        help="Override output path for expected/acc_test_expected.txt",
    )
    _ = parser.add_argument(
        "--check",
        action="store_true",
        help="Verify existing files match deterministic generator output without modifying them.",
    )
    _ = parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress informational stdout messages.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    out_dir: Path = args.out_dir
    asm_path: Path = args.asm if args.asm is not None else out_dir / "acc_test.s"
    hex_path: Path = args.hex if args.hex is not None else out_dir / "acc_test.txt"
    expected_path: Path = (
        args.expected
        if args.expected is not None
        else out_dir / "expected" / "acc_test_expected.txt"
    )

    instructions = build_program()
    sim_result = simulate_program(instructions)

    outputs: list[tuple[Path, str]] = [
        (asm_path, render_asm(instructions)),
        (hex_path, render_hex(instructions)),
        (expected_path, render_expected(sim_result)),
    ]

    if args.check:
        mismatches: list[str] = []
        for path, expected_content in outputs:
            if not path.is_file():
                mismatches.append(f"MISSING: {path}")
                continue
            actual_content = path.read_text(encoding="utf-8")
            if actual_content != expected_content:
                mismatches.append(f"MISMATCH: {path}")
        if mismatches:
            for msg in mismatches:
                print(msg)
            return 1
        if not args.quiet:
            print(
                f"CHECK OK: {len(instructions)} instructions, "
                f"{sim_result['cycles']} cycles (< {MAX_SIM_CYCLES}), all 3 files match."
            )
        return 0

    for path, content in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)

    if not args.quiet:
        regs: list[int] = sim_result["regs"]  # pyright: ignore[reportAssignmentType]
        print(
            f"Generated {len(instructions)} instructions ({sim_result['cycles']} cycles): "
            f"x10={regs[10]}, x11={regs[11]}, x12={regs[12]}, x13={regs[13]}, x14={regs[14]}"
        )
        for path, _ in outputs:
            print(f"  wrote {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
