#!/usr/bin/env python3
"""
Unit tests for e2e_tests/oracle.py and e2e_tests/gen_e2e_tests.py.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

E2E_DIR = Path(__file__).resolve().parent
REPO_ROOT = E2E_DIR.parent
if str(E2E_DIR) not in sys.path:
    sys.path.insert(0, str(E2E_DIR))

import gen_e2e_tests
import run_e2e
from oracle import (
    AcceleratorUnitState,
    RISCVCoreOracle,
    assemble,
    neuron_combinational,
    parse_hex_words,
    parse_state_out,
    u32,
)


class TestAssemblerAgainstRepoBinaries(unittest.TestCase):
    def test_gtktest_exact_encoding(self) -> None:
        expected = parse_hex_words(REPO_ROOT / "gtktest.txt")
        asm = """
            addi x5, x0, 10
            addi x6, x0, 3
            max x7, x5, x6
            mac x7, x5, x6
            sign x8, x7
        """
        actual = assemble(asm)
        self.assertEqual(actual, expected)

    def test_l_s_type_exact_encoding(self) -> None:
        expected = parse_hex_words(REPO_ROOT / "L_S_type.txt")
        asm = """
            lw  x1, 63(x0)
            sw  x1, 16(x0)
            lhu x2, 62(x0)
            sh  x2, 15(x0)
            lh  x3, 62(x0)
            sh  x3, 14(x0)
            lbu x4, 61(x0)
            sb  x4, 13(x0)
            lb  x5, 61(x0)
            sb  x5, 12(x0)
            lhu x6, 60(x0)
            sh  x6, 11(x0)
            lh  x7, 60(x0)
            sh  x7, 10(x0)
            lbu x8, 59(x0)
            sb  x8, 9(x0)
            lb  x9, 59(x0)
            sb  x9, 8(x0)
        """
        actual = assemble(asm)
        self.assertEqual(actual, expected)

    def test_r_type_exact_encoding(self) -> None:
        expected = parse_hex_words(REPO_ROOT / "R_type.txt")
        asm = """
            addi x1, x0, 5
            addi x2, x0, 12
            add  x3, x1, x2
            sub  x4, x1, x2
            sll  x5, x1, x2
            slt  x6, x1, x2
            sltu x7, x1, x2
            xor  x8, x1, x2
            srl  x9, x1, x2
            sra  x10, x1, x2
            or   x11, x1, x2
            and  x12, x1, x2
        """
        actual = assemble(asm)
        self.assertEqual(actual, expected)


class TestNeuronAndWrapperOracle(unittest.TestCase):
    def test_mandatory_10_vectors_and_boundaries(self) -> None:
        cases = [
            (4, 3, 2, 5, 22),
            (-4, 3, -2, 5, 0),
            (5, -4, 3, 2, 0),
            (-6, -5, 4, -2, 22),
            (10, 5, -10, 5, 0),
            (0, 0, 0, 0, 0),
            (-128, 0, 127, 0, 0),
            (-128, -128, -128, -128, 32768),
            (127, 127, 127, 127, 32258),
            (-128, 127, -128, 127, 0),
            # Additional ReLU -1/+1 and asymmetric checks
            (-128, 1, 127, 1, 0),
            (127, 1, -126, 1, 1),
            (-128, -128, 127, 127, 32513),
        ]
        for x1, w1, x2, w2, exp in cases:
            with self.subTest(vec=(x1, w1, x2, w2)):
                self.assertEqual(neuron_combinational(x1, w1, x2, w2), exp)

    def test_wrapper_truncation_reset_preservation_and_idle(self) -> None:
        acc = AcceleratorUnitState()
        self.assertEqual(acc.output(), 0)

        # Upper-24-bit garbage ignored; 32-bit sign-ext negatives work
        acc.step(1, 0, 0xDEADBE80, 0xCAFEBA80)  # (-128, -128)
        acc.step(1, 0, 0xFFFFFF80, 0x12345680)  # (-128, -128)
        self.assertEqual(acc.output(), 32768)

        # Idle cycles retain value
        for _ in range(10):
            self.assertEqual(acc.step(0, 0, 0x7F7F7F7F, 0xFFFFFFFF), 32768)

        # exec resets load_idx to 0 while preserving operands
        self.assertEqual(acc.step(0, 1, 0, 0), 32768)
        self.assertEqual(acc.load_idx, 0)
        self.assertEqual(acc.output(), 32768)

        # Single load overwrites pair 0 while keeping pair 1 (-128, -128 -> +16384)
        acc.step(1, 0, 0xFFFFFFFB, 0xFFFFFFFA)  # (-5, -6) -> +30
        self.assertEqual(acc.load_idx, 1)
        self.assertEqual(acc.output(), 30 + 16384)

        # exec resets load_idx mid-load back to 0
        acc.step(0, 1, 0, 0)
        self.assertEqual(acc.load_idx, 0)

        # reset clears all state
        acc.reset()
        self.assertEqual(acc.output(), 0)
        self.assertEqual(acc.load_idx, 0)


class TestRepoRegressionsAndGeneratedE2E(unittest.TestCase):
    def test_repo_gtktest_oracle(self) -> None:
        imem = parse_hex_words(REPO_ROOT / "gtktest.txt")
        oracle = RISCVCoreOracle(imem)
        oracle.run_instruction_count(len(imem))
        self.assertEqual(oracle.regs[7], 0x28)
        self.assertEqual(oracle.regs[8], 0x1)

    def test_repo_l_s_type_oracle(self) -> None:
        imem = parse_hex_words(REPO_ROOT / "L_S_type.txt")
        dmem = parse_hex_words(REPO_ROOT / "Data_Memory_Load.txt")
        oracle = RISCVCoreOracle(imem, dmem)
        oracle.run_until_complete(8, 0x0000007F, max_cycles=50)

        for line in (REPO_ROOT / "expected/L_S_type_expected.txt").read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "REGISTER":
                self.assertEqual(oracle.regs[int(parts[1])], int(parts[2], 16))
            elif parts[0] == "MEMORY":
                self.assertEqual(oracle.dmem[int(parts[1])], int(parts[2], 16))

    def test_generated_all_tiers_invariants_and_states(self) -> None:
        manifest = gen_e2e_tests.generate_all()
        self.assertGreaterEqual(len(manifest), 49)

        # Verify tier/FG coverage counts
        t1_fg3 = [m for m in manifest if m["tier"] == 1 and m["fg"] == "FG3"]
        t1_fg4 = [m for m in manifest if m["tier"] == 1 and m["fg"] == "FG4"]
        t1_fg5 = [m for m in manifest if m["tier"] == 1 and m["fg"] == "FG5"]
        t2_fg3 = [m for m in manifest if m["tier"] == 2 and m["fg"] == "FG3"]
        t2_fg4 = [m for m in manifest if m["tier"] == 2 and m["fg"] == "FG4"]
        t2_fg5 = [m for m in manifest if m["tier"] == 2 and m["fg"] == "FG5"]
        t3 = [m for m in manifest if m["tier"] == 3]
        t4 = [m for m in manifest if m["tier"] == 4]

        self.assertEqual(len(t1_fg3), 5)
        self.assertEqual(len(t1_fg4), 5)
        self.assertEqual(len(t1_fg5), 5)
        self.assertEqual(len(t2_fg3), 6)
        self.assertEqual(len(t2_fg4), 5)
        self.assertEqual(len(t2_fg5), 5)
        self.assertEqual(len(t3), 10)
        self.assertEqual(len(t4), 7)

        for item in manifest:
            tid = item["test_id"]
            with self.subTest(test_id=tid):
                imem = parse_hex_words(REPO_ROOT / item["imem_path"])
                dmem = parse_hex_words(REPO_ROOT / item["dmem_path"])
                self.assertLessEqual(len(imem), 64)
                self.assertEqual(len(dmem), 64)

                # Re-simulate from disk artifacts
                oracle = RISCVCoreOracle(imem, dmem)
                if item["negative_control"] == "timeout":
                    with self.assertRaises(TimeoutError):
                        oracle.run_until_complete(
                            item["complete_addr"],
                            int(item["complete_val"], 16),
                            max_cycles=item["max_cycles"],
                        )
                    continue

                cycles = oracle.run_until_complete(
                    item["complete_addr"],
                    int(item["complete_val"], 16),
                    max_cycles=item["max_cycles"],
                )
                self.assertEqual(cycles, item["expected_cycles"])
                if tid == "T4_APP_07":
                    self.assertGreater(cycles, 50)
                    self.assertLess(cycles, 200)
                else:
                    self.assertLess(cycles, 50)

                self.assertEqual(oracle.regs[0], 0)
                self.assertEqual(f"{oracle.pc:08x}", item["pc_if"])
                for idx in range(32):
                    self.assertEqual(f"{oracle.regs[idx]:08x}", item["regs"][idx])
                for idx in range(64):
                    self.assertEqual(f"{oracle.dmem[idx]:08x}", item["dmem"][idx])

                # Ensure negative-control mismatch really diverges from oracle
                exp_txt = (REPO_ROOT / item["expected_txt_path"]).read_text(encoding="utf-8")
                if item["negative_control"] == "mismatch":
                    self.assertIn("MEMORY 0 00000063", exp_txt)
                    self.assertNotEqual(oracle.dmem[0], 0x63)

        # Spot-check Tier 4 mathematical ground truths independently of oracle
        by_id = {m["test_id"]: m for m in manifest}
        app1 = by_id["T4_APP_01"]
        self.assertEqual(int(app1["dmem"][10], 16), 132)
        self.assertEqual(int(app1["dmem"][11], 16), 1)
        self.assertEqual(int(app1["dmem"][12], 16), 15)
        self.assertEqual(int(app1["dmem"][13], 16), 0xFFFFFFFF)

        app4 = by_id["T4_APP_04"]
        self.assertEqual([int(app4["dmem"][i], 16) for i in range(10, 14)], [0, 26, 0, 118])

        app7 = by_id["T4_APP_07"]
        self.assertEqual(
            [int(app7["dmem"][i], 16) for i in range(32, 40)],
            [22, 0, 22, 32768, 32258, 0, 0, 176],
        )


class TestRunnerHelpersAndStateParsing(unittest.TestCase):
    @staticmethod
    def _build_state_text(
        *,
        pc_if: str = "00000014",
        completion: str = "1",
        reg_overrides: dict[int, str] | None = None,
        mem_overrides: dict[int, str] | None = None,
        default_reg: str = "xxxxxxxx",
        default_mem: str = "00000000",
    ) -> str:
        lines = [f"PC_IF {pc_if}", f"COMPLETION {completion}", "REG 0 00000000"]
        r_ov = reg_overrides or {}
        m_ov = mem_overrides or {}
        for idx in range(1, 32):
            lines.append(f"REG {idx} {r_ov.get(idx, default_reg)}")
        for idx in range(64):
            lines.append(f"MEM {idx} {m_ov.get(idx, default_mem)}")
        return "\n".join(lines) + "\n"

    def test_parse_state_out_handles_xz_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "test.state"
            state_path.write_text(
                self._build_state_text(
                    pc_if="0000002c",
                    reg_overrides={1: "xxxxxxxx", 2: "ZZZZZZZZ", 3: "00xx1234", 7: "00000028"},
                    mem_overrides={0: "00000016", 5: "zzzz0000"},
                ),
                encoding="utf-8",
            )
            parsed = parse_state_out(state_path)
            self.assertEqual(parsed["pc_if"], 0x2C)
            self.assertEqual(parsed["completion"], 1)
            regs = parsed["regs"]
            mem = parsed["mem"]
            self.assertEqual(regs[0], 0)
            self.assertIsNone(regs[1])
            self.assertIsNone(regs[2])
            self.assertIsNone(regs[3])
            self.assertEqual(regs[7], 0x28)
            self.assertEqual(mem[0], 0x16)
            self.assertIsNone(mem[5])

            state_xz_pc = Path(td) / "xz_pc.state"
            state_xz_pc.write_text(
                self._build_state_text(pc_if="XXXXXXXX"),
                encoding="utf-8",
            )
            self.assertIsNone(parse_state_out(state_xz_pc)["pc_if"])

    def test_compare_state_with_expected_allows_unchecked_xz_and_rejects_checked_xz(self) -> None:
        item = {
            "test_id": "T_STATE_MOCK",
            "pc_if": "00000020",
            "checked_regs": [0, 7, 8],
            "regs": ["00000000"] * 32,
            "dmem": ["00000000"] * 64,
        }
        item["regs"][7] = "00000028"
        item["regs"][8] = "00000001"
        item["dmem"][0] = "00000016"

        with tempfile.TemporaryDirectory() as td:
            # Unwritten registers (e.g., x1..x6, x9..x31) are 'xxxxxxxx', checked regs are valid ints
            ok_path = Path(td) / "ok.state"
            ok_path.write_text(
                self._build_state_text(
                    pc_if="00000020",
                    reg_overrides={7: "00000028", 8: "00000001"},
                    mem_overrides={0: "00000016"},
                    default_reg="xxxxxxxx",
                ),
                encoding="utf-8",
            )
            run_e2e.compare_state_with_expected(ok_path, item)

            # Checked register x7 is 'xxxxxxxx' -> must fail
            bad_reg_path = Path(td) / "bad_reg.state"
            bad_reg_path.write_text(
                self._build_state_text(
                    pc_if="00000020",
                    reg_overrides={7: "xxxxxxxx", 8: "00000001"},
                    mem_overrides={0: "00000016"},
                ),
                encoding="utf-8",
            )
            with self.assertRaises(AssertionError):
                run_e2e.compare_state_with_expected(bad_reg_path, item)

            # Checked dmem[0] is 'xxxxxxxx' -> must fail
            bad_mem_path = Path(td) / "bad_mem.state"
            bad_mem_path.write_text(
                self._build_state_text(
                    pc_if="00000020",
                    reg_overrides={7: "00000028", 8: "00000001"},
                    mem_overrides={0: "xxxxxxxx"},
                ),
                encoding="utf-8",
            )
            with self.assertRaises(AssertionError):
                run_e2e.compare_state_with_expected(bad_mem_path, item)

            # PC_IF is 'xxxxxxxx' -> must fail
            bad_pc_path = Path(td) / "bad_pc.state"
            bad_pc_path.write_text(
                self._build_state_text(
                    pc_if="xxxxxxxx",
                    reg_overrides={7: "00000028", 8: "00000001"},
                    mem_overrides={0: "00000016"},
                ),
                encoding="utf-8",
            )
            with self.assertRaises(AssertionError):
                run_e2e.compare_state_with_expected(bad_pc_path, item)

    def test_verify_gtktest_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gtk_ok = Path(td) / "gtk_ok.state"
            gtk_ok.write_text(
                self._build_state_text(
                    pc_if="00000014",
                    reg_overrides={5: "0000000a", 6: "00000003", 7: "00000028", 8: "00000001"},
                    default_reg="xxxxxxxx",
                    default_mem="00000000",
                ),
                encoding="utf-8",
            )
            run_e2e.verify_gtktest_state(gtk_ok)

            gtk_bad = Path(td) / "gtk_bad.state"
            gtk_bad.write_text(
                self._build_state_text(
                    pc_if="00000014",
                    reg_overrides={7: "xxxxxxxx", 8: "00000001"},
                ),
                encoding="utf-8",
            )
            with self.assertRaises(AssertionError):
                run_e2e.verify_gtktest_state(gtk_bad)

    def test_check_log_clean(self) -> None:
        clean_log = (
            "# ** Warning: (vsim-3116) Problem reading symbols from /lib/libc.so.6\n"
            "# E2E_PASS tier=all module=NeuronAccelerator vectors=2074 errors=0\n"
            "# Errors: 0, Warnings: 7\n"
        )
        self.assertEqual(run_e2e.check_log_clean(clean_log), [])

        for bad_line in (
            "# ** Error: (vsim-1) illegal arguments for conditional expression",
            "# ** Warning: (vsim-8315) No condition is true in the unique/priority if/case statement.",
            "# Errors: 1, Warnings: 0",
            "# ** Error: syntax error near foo",
            "# ** Fatal: simulation aborted",
            "# MISMATCH: x10 expected 00000016 actual 00000000",
            "# E2E_FAIL tier=1 test=T1_FG3_01 timeout",
            "# acc_test TEST: FAIL",
        ):
            with self.subTest(bad_line=bad_line):
                self.assertTrue(len(run_e2e.check_log_clean(bad_line)) > 0)

        self.assertEqual(
            run_e2e.check_log_clean("# E2E_FAIL timeout\n# Errors: 0", allow_failure_markers=True),
            [],
        )
        self.assertTrue(
            len(
                run_e2e.check_log_clean(
                    "# ** Error: (vsim-1) bad\n# Errors: 1",
                    allow_failure_markers=True,
                )
            )
            > 0
        )

    def test_check_fg7_deliverables_portable_project_without_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rtl = root / "rtl"
            rtl.mkdir()
            for name in ("NeuronAccelerator.sv", "NeuronAcceleratorUnit.sv"):
                (rtl / name).touch()
            project = root / "risc-v extension.mpf"
            contents = (
                "Project_Files_Count = 2\n"
                "Project_File_0 = rtl/NeuronAccelerator.sv\n"
                "Project_File_1 = rtl/NeuronAcceleratorUnit.sv\n"
            )
            project.write_text(contents, encoding="utf-8")
            run_e2e.check_fg7_deliverables(repo_root=root)

            project.write_text(contents.replace(" = rtl/", f" = {rtl}/"), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "non-portable"):
                run_e2e.check_fg7_deliverables(repo_root=root)

            project.write_text(contents, encoding="utf-8")
            (root / "stray.vcd").touch()
            with self.assertRaisesRegex(RuntimeError, "stray"):
                run_e2e.check_fg7_deliverables(repo_root=root)


if __name__ == "__main__":
    unittest.main()
