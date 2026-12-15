#!/usr/bin/env python3
"""
E2E Test Runner Orchestrator for RISC-V Neural Accelerator (DIM0129 - 2026.2).
Invoked by e2e_tests/run_e2e.sh with an isolated temporary ModelSim work directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

E2E_DIR = Path(__file__).resolve().parent
REPO_ROOT = E2E_DIR.parent
if str(E2E_DIR) not in sys.path:
    sys.path.insert(0, str(E2E_DIR))

from oracle import RISCVCoreOracle, parse_hex_words, parse_state_out

RTL_DIR = REPO_ROOT / "RV32I-main" / "single_cycle_processor"
TB_DIR = REPO_ROOT / "RV32I-main" / "tb"
E2E_TB_DIR = E2E_DIR / "tb"
MANIFEST_PATH = E2E_DIR / "expected" / "manifest.json"

BASE_RTL_ORDER = [
    "ArithmeticLogicUnit.sv",
    "ComparatorUnit.sv",
    "ImmediateSignExtend.sv",
    "LoadStoreUnit.sv",
    "RegisterFile.sv",
    "CoreControlUnit.sv",
    "InstructionMemory.sv",
    "DataMemory.sv",
]

ACC_RTL_ORDER = [
    "NeuronAccelerator.sv",
    "NeuronAcceleratorUnit.sv",
]


def check_log_clean(log_text: str, *, allow_failure_markers: bool = False) -> List[str]:
    """Return a list of forbidden log patterns found in a ModelSim vlog/vsim log."""
    problems: List[str] = []
    for line in log_text.splitlines():
        if "(vsim-3116)" in line:
            continue
        if "(vsim-1)" in line:
            problems.append(f"vsim-1: {line.strip()}")
        elif "(vsim-8315)" in line:
            problems.append(f"vsim-8315: {line.strip()}")
        elif "** Error:" in line or "** Fatal:" in line:
            problems.append(f"tool error: {line.strip()}")
        elif re.search(r"\bErrors:\s*[1-9]\d*", line):
            problems.append(f"non-zero error count: {line.strip()}")
        elif not allow_failure_markers:
            if "MISMATCH" in line or "E2E_FAIL" in line or "TEST: FAIL" in line:
                problems.append(f"test failure: {line.strip()}")
    return problems


def run_cmd(
    cmd: Sequence[str],
    *,
    cwd: Path = REPO_ROOT,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(cmd),
        cwd=str(cwd),
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def init_modelsim_work(work_dir: Path) -> Tuple[Path, Dict[str, str]]:
    work_lib = work_dir / "work"
    ini_path = work_dir / "modelsim.ini"
    env = os.environ.copy()

    res_vlib = run_cmd(["vlib", str(work_lib)], cwd=work_dir, env=env)
    if res_vlib.returncode != 0:
        raise RuntimeError(f"vlib failed:\n{res_vlib.stdout}")

    res_vmap_c = run_cmd(["vmap", "-c"], cwd=work_dir, env=env)
    if res_vmap_c.returncode != 0:
        raise RuntimeError(f"vmap -c failed:\n{res_vmap_c.stdout}")

    env["MODELSIM"] = str(ini_path)
    res_vmap = run_cmd(["vmap", "work", str(work_lib)], cwd=work_dir, env=env)
    if res_vmap.returncode != 0:
        raise RuntimeError(f"vmap work failed:\n{res_vmap.stdout}")

    return work_lib, env


def vlog_compile(
    files: Sequence[Path],
    work_lib: Path,
    log_path: Path,
    env: Dict[str, str],
) -> None:
    cmd = ["vlog", "-sv", "-work", str(work_lib), "-l", str(log_path)] + [str(f) for f in files]
    res = run_cmd(cmd, cwd=REPO_ROOT, env=env)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else res.stdout
    problems = check_log_clean(log_text)
    if res.returncode != 0 or problems:
        detail = "\n".join(problems) if problems else res.stdout
        raise RuntimeError(f"vlog failed for {[f.name for f in files]}:\n{detail}\n--- log ---\n{log_text}")


def compile_all(work_dir: Path, strict_lint: bool) -> Tuple[Path, Dict[str, str], Dict[str, bool]]:
    work_lib, env = init_modelsim_work(work_dir)
    status: Dict[str, bool] = {
        "has_neuron_acc": (RTL_DIR / "NeuronAccelerator.sv").exists(),
        "has_neuron_unit": (RTL_DIR / "NeuronAcceleratorUnit.sv").exists(),
    }

    pkg_file = RTL_DIR / "risc_v_32_i_pkg.sv"
    if not pkg_file.exists():
        raise RuntimeError(f"Missing required package: {pkg_file}")

    # Stage 1: package first
    vlog_compile([pkg_file], work_lib, work_dir / "vlog_pkg.log", env)

    # Stage 2: base RTL
    base_files = [RTL_DIR / name for name in BASE_RTL_ORDER]
    missing_base = [str(f) for f in base_files if not f.exists()]
    if missing_base:
        raise RuntimeError(f"Missing base RTL files: {missing_base}")
    vlog_compile(base_files, work_lib, work_dir / "vlog_base.log", env)

    # Stage 3: accelerator RTL (strict order: NeuronAccelerator.sv before NeuronAcceleratorUnit.sv)
    for idx, acc_name in enumerate(ACC_RTL_ORDER):
        acc_path = RTL_DIR / acc_name
        if acc_path.exists():
            vlog_compile([acc_path], work_lib, work_dir / f"vlog_acc_{idx}.log", env)
        else:
            if strict_lint:
                raise RuntimeError(f"Strict mode: missing RTL file {acc_path}")
            print(f"[PENDING] Optional M2/M3 RTL not yet on disk: {acc_path.relative_to(REPO_ROOT)}")

    # Stage 4: ProcessorCore.sv
    core_file = RTL_DIR / "ProcessorCore.sv"
    vlog_compile([core_file], work_lib, work_dir / "vlog_core.log", env)

    # Stage 5: Testbenches (top.sv + e2e_tests/tb/*.sv)
    tb_files = [
        TB_DIR / "top.sv",
        E2E_TB_DIR / "tb_e2e_neuron_accelerator.sv",
        E2E_TB_DIR / "tb_e2e_neuron_accelerator_unit.sv",
        E2E_TB_DIR / "tb_e2e_core.sv",
    ]
    vlog_compile(tb_files, work_lib, work_dir / "vlog_tb.log", env)

    # Detect whether M4 integration is present in package + CCU
    pkg_text = pkg_file.read_text(encoding="utf-8", errors="replace")
    ccu_text = (RTL_DIR / "CoreControlUnit.sv").read_text(encoding="utf-8", errors="replace")
    status["has_m4_integration"] = ("RD_MUX_ACC" in pkg_text) and ("acc_load_en_o" in ccu_text)
    return work_lib, env, status


def run_vsim(
    work_lib: Path,
    tb_top: str,
    plusargs: Sequence[str],
    log_path: Path,
    env: Dict[str, str],
    *,
    expect_pass_marker: str = "E2E_PASS",
    allow_failure: bool = False,
) -> str:
    wlf_path = log_path.with_suffix(".wlf")
    cmd = [
        "vsim",
        "-c",
        "-lib",
        str(work_lib),
        "-l",
        str(log_path),
        "-wlf",
        str(wlf_path),
        "-do",
        "run -all; quit -f",
        tb_top,
    ] + list(plusargs)

    res = run_cmd(cmd, cwd=REPO_ROOT, env=env)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else res.stdout
    problems = check_log_clean(log_text, allow_failure_markers=allow_failure)
    if problems:
        raise RuntimeError(
            f"vsim {tb_top} {' '.join(plusargs)} produced forbidden diagnostics:\n"
            + "\n".join(problems)
            + f"\n--- log ---\n{log_text}"
        )
    if not allow_failure:
        if res.returncode != 0:
            raise RuntimeError(f"vsim {tb_top} exited with code {res.returncode}:\n{log_text}")
        if expect_pass_marker and expect_pass_marker not in log_text:
            raise RuntimeError(f"vsim {tb_top} did not emit '{expect_pass_marker}':\n{log_text}")
    return log_text


def compare_state_with_expected(state_out_path: Path, item: Dict[str, object]) -> None:
    parsed = parse_state_out(state_out_path)
    if parsed["completion"] != 1:
        raise AssertionError(f"{item['test_id']}: COMPLETION != 1 in {state_out_path}")
    exp_pc = int(str(item["pc_if"]), 16)
    actual_pc = parsed["pc_if"]
    if type(actual_pc) is not int or actual_pc != exp_pc:
        actual_pc_str = f"0x{actual_pc:08x}" if type(actual_pc) is int else repr(actual_pc)
        raise AssertionError(
            f"{item['test_id']}: PC_IF mismatch expected 0x{exp_pc:08x} actual {actual_pc_str}"
        )
    regs: Dict[int, Optional[int]] = parsed["regs"]  # type: ignore[assignment]
    reg0 = regs.get(0)
    if type(reg0) is not int or reg0 != 0:
        raise AssertionError(f"{item['test_id']}: x0 != 0 ({reg0!r})")
    exp_regs: List[str] = item["regs"]  # type: ignore[assignment]
    for r_idx in item["checked_regs"]:  # type: ignore[attr-defined]
        exp_val = int(exp_regs[r_idx], 16)
        act_val = regs.get(r_idx)
        if type(act_val) is not int or act_val != exp_val:
            act_str = f"0x{act_val:08x}" if type(act_val) is int else repr(act_val)
            raise AssertionError(
                f"{item['test_id']}: reg x{r_idx} mismatch expected 0x{exp_val:08x} actual {act_str}"
            )
    mem: Dict[int, Optional[int]] = parsed["mem"]  # type: ignore[assignment]
    exp_mem: List[str] = item["dmem"]  # type: ignore[assignment]
    for m_idx in range(64):
        exp_val = int(exp_mem[m_idx], 16)
        act_val = mem.get(m_idx)
        if type(act_val) is not int or act_val != exp_val:
            act_str = f"0x{act_val:08x}" if type(act_val) is int else repr(act_val)
            raise AssertionError(
                f"{item['test_id']}: dmem[{m_idx}] mismatch expected 0x{exp_val:08x} actual {act_str}"
            )


def verify_gtktest_state(gtk_state_path: Path) -> None:
    parsed_gtk = parse_state_out(gtk_state_path)
    if parsed_gtk["completion"] != 1:
        raise AssertionError(f"gtktest.txt COMPLETION != 1 in {gtk_state_path}")
    gtk_pc = parsed_gtk["pc_if"]
    if type(gtk_pc) is not int or gtk_pc != 0x14:
        raise AssertionError(f"gtktest.txt PC_IF mismatch: expected 0x00000014, got {gtk_pc!r}")
    gtk_regs: Dict[int, Optional[int]] = parsed_gtk["regs"]  # type: ignore[assignment]
    if type(gtk_regs.get(0)) is not int or gtk_regs.get(0) != 0:
        raise AssertionError(f"gtktest.txt x0 != 0: {gtk_regs.get(0)!r}")
    x7_val = gtk_regs.get(7)
    x8_val = gtk_regs.get(8)
    if type(x7_val) is not int or type(x8_val) is not int or x7_val != 0x28 or x8_val != 0x1:
        raise AssertionError(
            f"gtktest.txt mismatch: expected x7=0x28 x8=0x1, got x7={x7_val!r} x8={x8_val!r}"
        )
    gtk_mem: Dict[int, Optional[int]] = parsed_gtk["mem"]  # type: ignore[assignment]
    for m_idx in range(64):
        m_val = gtk_mem.get(m_idx)
        if type(m_val) is not int or m_val != 0:
            raise AssertionError(f"gtktest.txt dmem[{m_idx}] expected 0x00000000, got {m_val!r}")


def run_python_self_tests() -> None:
    loader = unittest.TestLoader()
    suite = loader.discover(str(E2E_DIR), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        raise RuntimeError("Python unit self-tests failed")


def check_fg6_deliverables(work_lib: Path, work_dir: Path, env: Dict[str, str]) -> None:
    print("[FG6] Checking integrated acc_test & generator deliverables...")
    required = [
        REPO_ROOT / "scripts" / "gen_acc_test.py",
        REPO_ROOT / "acc_test.s",
        REPO_ROOT / "acc_test.txt",
        REPO_ROOT / "expected" / "acc_test_expected.txt",
    ]
    missing = [str(p.relative_to(REPO_ROOT)) for p in required if not p.exists()]
    if missing:
        raise RuntimeError(f"FG6 missing deliverables: {missing}")

    imem = parse_hex_words(REPO_ROOT / "acc_test.txt")
    if not (1 <= len(imem) <= 40):
        raise RuntimeError(f"FG6 acc_test.txt instruction count {len(imem)} not in 1..40")

    exp_text = (REPO_ROOT / "expected" / "acc_test_expected.txt").read_text(encoding="utf-8")
    for expected_val in ("00000016", "00000000", "00008000"):
        if expected_val not in exp_text.lower():
            raise RuntimeError(f"FG6 expected/acc_test_expected.txt missing {expected_val}")
    if "COMPLETE" not in exp_text:
        raise RuntimeError("FG6 expected/acc_test_expected.txt missing COMPLETE record")

    # Run acc_test in top.sv with isolated work_lib
    zero_dmem = E2E_DIR / "data" / "T1_FG3_01_dmem.txt"
    log_path = work_dir / "vsim_fg6_acc_test_top.log"
    run_vsim(
        work_lib,
        "top",
        [
            "+TEST=acc_test",
            f"+IMEM={REPO_ROOT / 'acc_test.txt'}",
            f"+DMEM={zero_dmem}",
            "+TERMINATION=completion_store",
        ],
        log_path,
        env,
        expect_pass_marker="acc_test TEST: PASS",
    )
    # Verify acc_test against bit-exact RISCVCoreOracle using expected/acc_test_expected.txt
    acc_oracle = RISCVCoreOracle(imem)
    complete_addr: Optional[int] = None
    complete_val: Optional[int] = None
    exp_regs_acc: List[Tuple[int, int]] = []
    exp_mem_acc: List[Tuple[int, int]] = []
    for raw_line in exp_text.splitlines():
        parts = raw_line.strip().split()
        if len(parts) == 3:
            if parts[0] == "COMPLETE":
                complete_addr, complete_val = int(parts[1]), int(parts[2], 16)
            elif parts[0] == "REGISTER":
                exp_regs_acc.append((int(parts[1]), int(parts[2], 16)))
            elif parts[0] == "MEMORY":
                exp_mem_acc.append((int(parts[1]), int(parts[2], 16)))
    if complete_addr is None or complete_val is None:
        raise RuntimeError("FG6 expected/acc_test_expected.txt missing valid COMPLETE line")
    acc_cycles = acc_oracle.run_until_complete(complete_addr, complete_val, max_cycles=49)
    for r_i, r_v in exp_regs_acc:
        if acc_oracle.regs[r_i] != r_v:
            raise AssertionError(f"FG6 acc_test oracle reg x{r_i} mismatch: expected 0x{r_v:08x}, got 0x{acc_oracle.regs[r_i]:08x}")
    for m_i, m_v in exp_mem_acc:
        if acc_oracle.dmem[m_i] != m_v:
            raise AssertionError(f"FG6 acc_test oracle dmem[{m_i}] mismatch: expected 0x{m_v:08x}, got 0x{acc_oracle.dmem[m_i]:08x}")
    print(f"[FG6] acc_test oracle verified in {acc_cycles} cycles (<50)")

    # Negative control against top.sv: missing sentinel must report timeout FAIL
    neg_log = run_vsim(
        work_lib,
        "top",
        [
            "+TEST=acc_test",
            f"+IMEM={E2E_DIR / 'programs' / 'T2_FG6_03_NEG.txt'}",
            f"+DMEM={E2E_DIR / 'data' / 'T2_FG6_03_NEG_dmem.txt'}",
            "+TERMINATION=completion_store",
        ],
        work_dir / "vsim_fg6_neg_top.log",
        env,
        allow_failure=True,
    )
    if "TEST: PASS" in neg_log or "timeout after 50 cycles" not in neg_log:
        raise RuntimeError(f"FG6 top.sv negative control did not report timeout:\n{neg_log}")
    print("[FG6] PASS: acc_test.txt + top.sv + negative control passed")


def check_fg7_deliverables(repo_root: Path = REPO_ROOT) -> None:
    print("[FG7] Checking ModelSim project and layout hygiene...")
    mpf_path = repo_root / "risc-v extension.mpf"
    mpf_text = mpf_path.read_text(encoding="utf-8", errors="replace")
    sources = re.findall(r"(?m)^Project_File_\d+ = (.+)$", mpf_text)
    count = re.search(r"(?m)^Project_Files_Count = (\d+)$", mpf_text)
    if not count or int(count[1]) != len(sources):
        raise RuntimeError("FG7 .mpf source count does not match its project entries")
    for source in sources:
        path = Path(source)
        if path.is_absolute() or ".." in path.parts or not (repo_root / path).is_file():
            raise RuntimeError(f"FG7 missing or non-portable .mpf source: {source}")
    for source in ("NeuronAccelerator.sv", "NeuronAcceleratorUnit.sv"):
        if not any(Path(entry).name == source for entry in sources):
            raise RuntimeError(f"FG7 .mpf missing {source}")

    # Layout hygiene: no stray .vcd or .log in repo root
    stray = [p.name for p in repo_root.iterdir() if p.is_file() and p.suffix in (".vcd", ".log")]
    if stray:
        raise RuntimeError(f"FG7 stray .vcd/.log files in repo root: {stray}")
    print("[FG7] PASS")


def check_fg8_deliverables() -> None:
    print("[FG8] Checking the Typst report and simulation guide...")
    report = REPO_ROOT / "docs" / "relatorio_tecnico.typ"
    guide = REPO_ROOT / "compile_commands.md"
    for path in (report, guide):
        if not path.is_file():
            raise RuntimeError(f"FG8 missing file: {path.relative_to(REPO_ROOT)}")

    report_text = report.read_text(encoding="utf-8")
    for topic in ("<arquitetura-rv32i>", "32768", "OP_CUSTOM_0", "acc_load", "acc_exec", "max", "mac", "sign"):
        if topic not in report_text:
            raise RuntimeError(f"FG8 {report.relative_to(REPO_ROOT)} missing '{topic}'")

    guide_text = guide.read_text(encoding="utf-8")
    if "e2e_tests/run_e2e.sh" not in guide_text or "18.1" not in guide_text:
        raise RuntimeError("FG8 compile_commands.md missing the ModelSim 18.1 E2E guide")
    print("[FG8] PASS")


def run_tiers(
    tier_arg: str,
    work_dir: Path,
    work_lib: Path,
    env: Dict[str, str],
    status: Dict[str, bool],
    rtl_only: bool,
) -> None:
    tiers = [1, 2, 3, 4] if tier_arg == "all" else [int(tier_arg)]
    manifest: List[Dict[str, object]] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # Tier 1 & Tier 2 standalone accelerator TBs
    if 1 in tiers:
        if not status["has_neuron_acc"]:
            raise RuntimeError("Tier 1 FG1 requires RV32I-main/single_cycle_processor/NeuronAccelerator.sv")
        run_vsim(
            work_lib,
            "tb_e2e_neuron_accelerator",
            ["+TIER=1"],
            work_dir / "vsim_t1_neuron_acc.log",
            env,
        )
        print("[T1 FG1] tb_e2e_neuron_accelerator +TIER=1 PASS")

        if not status["has_neuron_unit"]:
            raise RuntimeError("Tier 1 FG2 requires RV32I-main/single_cycle_processor/NeuronAcceleratorUnit.sv")
        run_vsim(
            work_lib,
            "tb_e2e_neuron_accelerator_unit",
            ["+TIER=1"],
            work_dir / "vsim_t1_neuron_unit.log",
            env,
        )
        print("[T1 FG2] tb_e2e_neuron_accelerator_unit +TIER=1 PASS")

    if 2 in tiers:
        if not status["has_neuron_acc"]:
            raise RuntimeError("Tier 2 FG1 requires RV32I-main/single_cycle_processor/NeuronAccelerator.sv")
        run_vsim(
            work_lib,
            "tb_e2e_neuron_accelerator",
            ["+TIER=2"],
            work_dir / "vsim_t2_neuron_acc.log",
            env,
        )
        print("[T2 FG1] tb_e2e_neuron_accelerator +TIER=2 PASS")

        if not status["has_neuron_unit"]:
            raise RuntimeError("Tier 2 FG2 requires RV32I-main/single_cycle_processor/NeuronAcceleratorUnit.sv")
        run_vsim(
            work_lib,
            "tb_e2e_neuron_accelerator_unit",
            ["+TIER=2"],
            work_dir / "vsim_t2_neuron_unit.log",
            env,
        )
        print("[T2 FG2] tb_e2e_neuron_accelerator_unit +TIER=2 PASS")

    # Core tests across requested tiers
    core_items = [m for m in manifest if m["tier"] in tiers]
    if core_items and not status["has_m4_integration"]:
        # Check if any selected core test actually needs M4 (FG3/T3/T4) vs base core
        needs_m4 = any("FG3" in str(m["fg"]) or m["tier"] in (3, 4) for m in core_items)
        if needs_m4:
            raise RuntimeError(
                "Selected core tests require M4 RV32I integration (RD_MUX_ACC / acc_load_en_o / acc_unit)"
            )

    for item in core_items:
        tid = str(item["test_id"])
        state_out = work_dir / f"{tid}.state"
        log_path = work_dir / f"vsim_{tid}.log"
        plusargs = [
            f"+TIER={item['tier']}",
            f"+TEST={tid}",
            f"+IMEM={REPO_ROOT / str(item['imem_path'])}",
            f"+DMEM={REPO_ROOT / str(item['dmem_path'])}",
            f"+EXPECTED={REPO_ROOT / str(item['expected_txt_path'])}",
            f"+TERMINATION={item['termination']}",
            f"+MAX_CYCLES={item['max_cycles']}",
            f"+STATE_OUT={state_out}",
        ]
        if item["negative_control"] == "timeout":
            log_txt = run_vsim(work_lib, "tb_e2e_core", plusargs, log_path, env, allow_failure=True)
            if "E2E_PASS" in log_txt or "timeout after" not in log_txt:
                raise RuntimeError(f"Negative control {tid} did not fail with timeout as expected:\n{log_txt}")
            print(f"[NEG PASS] {tid} timed out as expected")
        elif item["negative_control"] == "mismatch":
            log_txt = run_vsim(work_lib, "tb_e2e_core", plusargs, log_path, env, allow_failure=True)
            if "E2E_PASS" in log_txt or "MISMATCH:" not in log_txt:
                raise RuntimeError(f"Negative control {tid} did not fail with MISMATCH as expected:\n{log_txt}")
            print(f"[NEG PASS] {tid} caught MISMATCH as expected")
        else:
            run_vsim(work_lib, "tb_e2e_core", plusargs, log_path, env, expect_pass_marker="E2E_PASS")
            compare_state_with_expected(state_out, item)
            print(f"[PASS] {tid} (tier={item['tier']} fg={item['fg']})")

    # Existing repo regressions via top.sv in Tier 1
    if 1 in tiers:
        run_vsim(
            work_lib,
            "top",
            [
                "+TEST=L_S_type",
                f"+IMEM={REPO_ROOT / 'L_S_type.txt'}",
                f"+DMEM={REPO_ROOT / 'Data_Memory_Load.txt'}",
                "+TERMINATION=completion_store",
            ],
            work_dir / "vsim_repo_ls_type.log",
            env,
            expect_pass_marker="L_S_type TEST: PASS",
        )
        print("[PASS] Repo regression L_S_type via top.sv")

        gtk_state = work_dir / "repo_gtktest.state"
        run_vsim(
            work_lib,
            "top",
            [
                "+TEST=custom",
                f"+IMEM={REPO_ROOT / 'gtktest.txt'}",
                f"+DMEM={E2E_DIR / 'data' / 'T1_FG3_01_dmem.txt'}",
                "+TERMINATION=instruction_count",
                "+INSTRUCTION_COUNT=5",
                f"+STATE_OUT={gtk_state}",
            ],
            work_dir / "vsim_repo_gtktest.log",
            env,
            expect_pass_marker="custom TEST: PASS",
        )
        verify_gtktest_state(gtk_state)
        print("[PASS] Repo regression custom/gtktest.txt via top.sv (x7=0x28, x8=0x1)")

    # FG6-FG8 deliverable checks unless --rtl-only
    if not rtl_only and (1 in tiers or 2 in tiers):
        check_fg6_deliverables(work_lib, work_dir, env)
        check_fg7_deliverables()
        check_fg8_deliverables()


def main() -> int:
    parser = argparse.ArgumentParser(description="E2E test orchestrator")
    parser.add_argument("--tier", choices=["1", "2", "3", "4", "all"], default="all")
    parser.add_argument("--rtl-only", action="store_true")
    parser.add_argument("--lint-only", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--keep-tmp", action="store_true")
    parser.add_argument("--work-dir", type=Path, default=None)
    args = parser.parse_args()

    # Step 1: Python unit self-tests
    run_python_self_tests()
    if args.self_test:
        print("E2E_SELF_TEST_PASS")
        return 0

    own_tmp = args.work_dir is None
    work_dir = args.work_dir or Path(tempfile.mkdtemp(prefix="e2e_modelsim_"))
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        work_lib, env, status = compile_all(work_dir, strict_lint=args.strict)
        if args.lint_only:
            print("E2E_LINT_PASS")
            return 0
        run_tiers(args.tier, work_dir, work_lib, env, status, rtl_only=args.rtl_only)
        print(f"E2E_SUITE_PASS tier={args.tier}")
        return 0
    finally:
        if own_tmp and not args.keep_tmp and work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
