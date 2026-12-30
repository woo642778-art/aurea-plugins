#!/usr/bin/env python3
"""patch_series_check.py 테스트.

실행: python3 tools/test_patch_series.py (editor/에서)
파일명이 *_check.py로 끝나면 verify_all이 py-script 스위트로 잘못
발견하므로 일부러 그 접미사를 피했다. 이 파일은 수동 실행용이고,
체크 스크립트 내장 음성 대조군(run_selftest)이 verify_all 경로를 지킨다.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "patch_series_check", os.path.join(HERE, "patch_series_check.py"))
psc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(psc)


def parse_ok(name, data):
    secs, errs, _ = psc.parse_patch(name, data)
    assert not errs, errs
    return secs


CREATE_X = (b"diff --git a/x.txt b/x.txt\nnew file mode 100644\n"
            b"index 0000000..94954ab\n--- /dev/null\n+++ b/x.txt\n"
            b"@@ -0,0 +1,2 @@\n+hello\n+world\n")


class TestRealSeries(unittest.TestCase):
    def test_real_series_passes(self):
        r = psc.run_checks(psc.DEFAULT_PATCH_DIR, psc.ROOT)
        # 구조 영역은 항상 깨끗해야 한다. mirrors는 병렬 슬라이스가
        # 소스를 고치고 내장 사본 재생성 전인 중간 상태에서는 정당하게
        # 실패할 수 있어(2026-12-30 x86_64 실측), 그 경우 오류 형식이
        # 불일치 보고인지까지만 본다. 게이트는 verify_all 실행이다.
        for area in ("numbering", "parse", "partial-apply"):
            self.assertNotIn(area, r["errors"], r["errors"].get(area))
        for e in r["errors"].get("mirrors", []):
            self.assertIn("regenerate the embedded copy", e)
        self.assertGreaterEqual(r["patch_count"], 44)
        self.assertEqual(len(r["mirrors_ok"])
                         + len(r["errors"].get("mirrors", [])),
                         len(psc.MIRRORS))
        # 필수 사본이 표에 있는지 (0036 x86_64, 0043 pe_pf 최종본)
        for p in ("shared/cpp/ae_hostemu/x86_64.cpp",
                  "shared/cpp/ae_hostemu/pe_pf.cpp"):
            self.assertIn(p, psc.MIRRORS)
        stats = r["stats"]
        self.assertEqual(
            stats["creates"] + stats["modifies"] + stats["deletes"],
            stats["sections"])
        self.assertGreater(stats["verified_old_lines"], 0)
        self.assertGreater(stats["assumed_old_lines"], 0)

    def test_selftest_controls(self):
        errors, cases = psc.run_selftest()
        self.assertEqual(errors, [])
        self.assertGreaterEqual(cases, 10)


class TestParser(unittest.TestCase):
    def test_plain_section_create(self):
        # 패치 0032 형식: diff --git 없이 ---/+++ 와 -0,0
        data = (b"--- a/a/b.kt\n+++ b/a/b.kt\n@@ -0,0 +1,2 @@\n"
                b"+package a\n+class B\n")
        secs = parse_ok("0032-x.patch", data)
        self.assertEqual(secs[0].kind, "create")
        self.assertTrue(secs[0].plain)

    def test_truncated_hunk_rejected(self):
        _, errs, _ = psc.parse_patch(
            "0001-x.patch", CREATE_X.replace(b"+1,2", b"+1,3"))
        self.assertTrue(any("truncated" in e for e in errs), errs)

    def test_wrong_new_start_rejected(self):
        data = (b"diff --git a/x.txt b/x.txt\nindex 1111111..2222222\n"
                b"--- a/x.txt\n+++ b/x.txt\n@@ -10,3 +99,3 @@\n a\n-b\n+c\n")
        _, errs, _ = psc.parse_patch("0001-x.patch", data)
        self.assertTrue(any("new_start should be" in e for e in errs), errs)

    def test_overlapping_hunks_rejected(self):
        data = (b"diff --git a/x.txt b/x.txt\nindex 1111111..2222222\n"
                b"--- a/x.txt\n+++ b/x.txt\n"
                b"@@ -10,3 +10,3 @@\n a\n-b\n+c\n"
                b"@@ -11,3 +11,3 @@\n b\n-c\n+d\n")
        _, errs, _ = psc.parse_patch("0001-x.patch", data)
        self.assertTrue(any("overlap" in e for e in errs), errs)

    def test_binary_and_rename_rejected_loudly(self):
        for header in (b"GIT binary patch\n", b"rename from x.txt\n"):
            data = (b"diff --git a/x.txt b/x.txt\n" + header +
                    b"--- a/x.txt\n+++ b/x.txt\n@@ -1,1 +1,1 @@\n-a\n+b\n")
            _, errs, _ = psc.parse_patch("0001-x.patch", data)
            self.assertTrue(any("unsupported" in e for e in errs),
                            (header, errs))

    def test_stray_line_rejected(self):
        _, errs, _ = psc.parse_patch("0001-x.patch", b"hello\n" + CREATE_X)
        self.assertTrue(any("stray" in e for e in errs), errs)


class TestSimulate(unittest.TestCase):
    def test_exact_context_not_found_is_error(self):
        bad = (b"diff --git a/x.txt b/x.txt\nindex 94954ab..c4c0417\n"
               b"--- a/x.txt\n+++ b/x.txt\n@@ -1,2 +1,2 @@\n HELLO\n"
               b"-world\n+there\n")
        parsed = [("0001-a.patch", parse_ok("0001-a.patch", CREATE_X)),
                  ("0002-b.patch", parse_ok("0002-b.patch", bad))]
        _, errors, _, _ = psc.simulate(parsed)
        self.assertTrue(any("context not found anywhere" in e
                            for e in errors), errors)

    def test_delete_then_modify_is_error(self):
        delete = (b"diff --git a/x.txt b/x.txt\ndeleted file mode 100644\n"
                  b"index 94954ab..0000000\n--- a/x.txt\n+++ /dev/null\n"
                  b"@@ -1,2 +0,0 @@\n-hello\n-world\n")
        modify = (b"diff --git a/x.txt b/x.txt\nindex 94954ab..c4c0417\n"
                  b"--- a/x.txt\n+++ b/x.txt\n@@ -1,2 +1,2 @@\n hello\n"
                  b"-world\n+there\n")
        parsed = [("0001-a.patch", parse_ok("0001-a.patch", CREATE_X)),
                  ("0002-b.patch", parse_ok("0002-b.patch", delete)),
                  ("0003-c.patch", parse_ok("0003-c.patch", modify))]
        _, errors, _, _ = psc.simulate(parsed)
        self.assertTrue(any("after it was deleted" in e for e in errors),
                        errors)

    def test_strict_index_promotes_chain_break(self):
        brk = (b"diff --git a/x.txt b/x.txt\nindex 1234567..c4c0417\n"
               b"--- a/x.txt\n+++ b/x.txt\n@@ -1,2 +1,2 @@\n hello\n"
               b"-world\n+there\n")
        parsed = [("0001-a.patch", parse_ok("0001-a.patch", CREATE_X)),
                  ("0002-b.patch", parse_ok("0002-b.patch", brk))]
        _, errors, _, diag = psc.simulate(parsed)
        self.assertEqual(errors, [])
        self.assertTrue(any("index chain break" in d for d in diag), diag)
        _, errors2, _, _ = psc.simulate(parsed, strict_index=True)
        self.assertTrue(any("index chain break" in e for e in errors2),
                        errors2)

    def test_numbering(self):
        errs, _ = psc.check_numbering(["0001-a.patch", "0002-b.patch"])
        self.assertEqual(errs, [])
        errs, _ = psc.check_numbering(["0001-a.patch", "0003-c.patch"])
        self.assertTrue(errs)
        errs, _ = psc.check_numbering(["0001-a.patch", "0001-b.patch"])
        self.assertTrue(errs)


class TestMirrors(unittest.TestCase):
    def test_mirror_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as root:
            src_rel = psc.MIRRORS["shared/cpp/ae_hostemu/x86_64.cpp"]
            dst = os.path.join(root, src_rel)
            os.makedirs(os.path.dirname(dst))
            with open(dst, "wb") as f:
                f.write(b"different content\n")
            st = psc.FileState()
            st.lines = [b"hello"]
            st.exact = True
            st.alive = True
            st.touches = [("0036-x.patch", "create")]
            states = {"shared/cpp/ae_hostemu/x86_64.cpp": st}
            _, errors = psc.check_mirrors(states, root)
            self.assertTrue(any("x86_64.cpp" in e and "!=" in e
                                for e in errors), errors)


@unittest.skipUnless(shutil.which("git"), "git 없음")
class TestGitApplyCrossCheck(unittest.TestCase):
    """시뮬레이션 의미론을 실제 git apply(합성 트리, 업스트림 아님)와 대조."""

    def test_offset_apply_matches_git(self):
        # 패치1이 파일을 생성(내용 전부 알려짐), 패치2는 명시 좌표가
        # 5줄 어긋난 채 작성됨(병렬 베이스 생성 상황). git apply의
        # 오프셋 탐색과 시뮬레이션 최종 내용이 바이트까지 같아야 한다.
        body = b"".join(b"+line%d\n" % i for i in range(1, 21))
        p1 = (b"diff --git a/u.txt b/u.txt\nnew file mode 100644\n"
              b"--- /dev/null\n+++ b/u.txt\n@@ -0,0 +1,20 @@\n" + body)
        p2 = (b"diff --git a/u.txt b/u.txt\nindex 1111111..3333333\n"
              b"--- a/u.txt\n+++ b/u.txt\n@@ -14,3 +14,3 @@\n line9\n"
              b"-line10\n+LINE10\n line11\n")
        with tempfile.TemporaryDirectory() as td:
            for name, data in (("p1.patch", p1), ("p2.patch", p2)):
                with open(os.path.join(td, name), "wb") as f:
                    f.write(data)
                subprocess.run(["git", "apply", name], cwd=td,
                               check=True, capture_output=True)
            git_result = open(os.path.join(td, "u.txt"), "rb").read()

        parsed = [("0001-a.patch", parse_ok("0001-a.patch", p1)),
                  ("0002-b.patch", parse_ok("0002-b.patch", p2))]
        states, errors, stats, _ = psc.simulate(parsed)
        self.assertEqual(errors, [])
        self.assertEqual(stats["hunks_offset"], 1)
        self.assertEqual(states["u.txt"].content(), git_result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
