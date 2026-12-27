#!/usr/bin/env python3
"""verify_all.py — AUREA 에디터 통합 검증 러너 (2026-12-28).

흩어져 있는 기존 테스트/체크를 한 번에 찾아 실행하고, 실패를 원인
taxonomy로 분류하고, 회귀 레지스트리(verify/regressions.json)와 대조해
"새 실패(회귀)"와 "알려진 실패"를 구분하고, 리포트를 남긴다.

원칙 (docs/VERIFICATION.md):
- 통과/실패/미실행(not-run)을 절대 섞지 않는다. 의존성이 없어 못 돌린
  것은 실패가 아니라 not-run + 사유로 기록한다.
- 이 러너의 통과는 "오프라인 수치/정적 검증"이지 Kotlin/C++ 컴파일도,
  디바이스 렌더도 아니다. 리포트에 검증 등급(grade)을 명시한다.
- 알려진 실패를 자동으로 숨기지 않는다. 레지스트리 갱신은
  --update-registry를 명시했을 때만 하고, 그때도 항목을 지우지 않고
  status를 바꾼다.

사용법:
  python3 tools/verify_all.py              # 빠른 등급: unittest+수치+정적
  python3 tools/verify_all.py --full       # + Node/CanvasKit 오프라인 렌더 체크
  python3 tools/verify_all.py --list       # 실행 없이 발견된 스위트 목록
  python3 tools/verify_all.py --update-registry
  python3 tools/verify_all.py --timeout 300 --only group-a,track

종료 코드: 0 = 새 실패 없음(알려진 실패는 있어도 됨, 단 리포트에 표시)
           1 = 새 실패(회귀 후보) 있음
           2 = 러너 자체 오류
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # editor/
VERIFY_DIR = os.path.join(ROOT, "verify")
REGISTRY_PATH = os.path.join(VERIFY_DIR, "regressions.json")

# ---------------------------------------------------------------- taxonomy
# 실패 원인 분류. 순서대로 첫 매칭을 쓴다. 새 패턴은 여기에 추가하고
# docs/VERIFICATION.md의 표와 함께 갱신한다.
TAXONOMY = [
    ("no-tests-discovered", r"NO TESTS RAN|Ran 0 tests"),
    ("environment-missing", r"command not found|No such file or directory: '?(node|g\+\+|kotlin|java)|FileNotFoundError.*(node|simulation\.h)"),
    ("dependency-missing", r"ModuleNotFoundError|ImportError|Cannot find module|ERR_MODULE_NOT_FOUND|canvaskit.*(not found|missing)"),
    ("syntax-compile", r"SyntaxError|IndentationError|error TS|compilation (failed|error)|SkSL.*(compile|error)|RuntimeEffect.*null"),
    ("data-missing", r"FileNotFoundError|ENOENT|No such file"),
    ("timeout", r"TimeoutExpired|timed out|ETIMEDOUT"),
    ("numeric-mismatch", r"AssertionError.*(not almost equal|!=|not greater|not less)|mean.*diff|pixel.*diff|NaN|edge alpha"),
    ("assertion", r"AssertionError|assert|FAIL[: ]"),
    ("crash", r"Segmentation|SIGSEGV|SIGABRT|core dumped|Traceback"),
]


def classify(text):
    for name, pat in TAXONOMY:
        if re.search(pat, text, re.I):
            return name
    return "unknown"


# ---------------------------------------------------------------- discovery
def discover():
    """실행 가능한 스위트를 찾는다. 하드코딩 목록이 아니라 파일시스템 기준."""
    suites = []
    feat = os.path.join(ROOT, "features")
    if os.path.isdir(feat):
        for group in sorted(os.listdir(feat)):
            tdir = os.path.join(feat, group, "tests")
            if not os.path.isdir(tdir):
                continue
            for f in sorted(os.listdir(tdir)):
                if not (f.startswith("test_") and f.endswith(".py")):
                    continue
                path = os.path.join(tdir, f)
                body = open(path, encoding="utf-8", errors="replace").read()
                if "unittest" in body and "TestCase" in body:
                    suites.append({
                        "id": f"unittest:{group}",
                        "kind": "unittest",
                        "grade": "offline-numeric",
                        "dir": tdir,
                        "tier": "quick",
                    })
                else:
                    # group-d처럼 함수형 테스트 + 자체 러너인 경우:
                    # 파일을 직접 실행하고 PASS/FAIL 줄을 센다.
                    # (unittest discover로 돌리면 0개 실행되고도 조용히
                    #  지나갈 수 있어, 그 함정을 여기서 막는다.)
                    suites.append({
                        "id": f"pytests:{group}",
                        "kind": "py-script",
                        "grade": "offline-numeric",
                        "path": path,
                        "tier": "quick",
                    })
    # foundation/tests, apps/tests — 토대·앱 코어 unittest 스위트
    for name in ("foundation", "apps"):
        tdir = os.path.join(ROOT, name, "tests")
        if os.path.isdir(tdir) and any(
                f.startswith("test_") and f.endswith(".py")
                for f in os.listdir(tdir)):
            suites.append({
                "id": f"unittest:{name}",
                "kind": "unittest",
                "grade": "offline-numeric",
                "dir": tdir,
                "tier": "quick",
            })
    # tools/*_check.py — 자체 PASS/FAIL 출력 + 종료 코드 규약인 것만
    tools = os.path.join(ROOT, "tools")
    for f in sorted(os.listdir(tools)):
        if f.endswith("_check.py"):
            suites.append({
                "id": f"script:{f[:-3]}",
                "kind": "py-script",
                "grade": "offline-numeric",
                "path": os.path.join(tools, f),
                "tier": "quick",
            })
    # 정적 스위트 (항상)
    for sid, fn in [("static:patches", check_patches),
                    ("static:catalog", check_catalog),
                    ("static:render-json", check_render_json)]:
        suites.append({"id": sid, "kind": "static", "grade": "static",
                       "fn": fn, "tier": "quick"})
    # Node/CanvasKit 오프라인 렌더·시뮬레이션 체크 (--full)
    node_checks = [
        ("node:panel-sim", ["tools/panel_sim.mjs", "--out", "verify/panel-sim-latest.json"]),
        # time-cache 기본 해상도(192x108)는 이 VM(1.5 CPU)에서 600초 상한을
        # 넘긴다(2026-12-28 실측 timeout). 128x72로 줄여도 순차/스크럽/
        # 체크포인트 픽셀 일치 판정은 그대로이며 276초에 5/5 통과했다.
        # 기본 해상도 전수 확인은 수동으로 따로 돌린다.
        ("node:time-cache", ["tools/time_cache_check.mjs", "--size", "128x72",
                             "--out", "verify/time-cache-latest.json"]),
        ("node:particle-render", ["tools/particle_render_check.mjs", "--out", "verify/particle-render-latest.json"]),
        ("node:host-graph-effects5", ["tools/host_graph_check.mjs", "effects",
                                      "--out", "verify/host-graph-latest.json"]),
        ("node:sksl-effects5", ["tools/sksl_check.mjs", "effects", "--out", "-"]),
    ]
    for sid, argv in node_checks:
        if os.path.exists(os.path.join(ROOT, argv[0])):
            suites.append({"id": sid, "kind": "node", "grade": "offline-render",
                           "argv": argv, "tier": "full"})
    # C++ 체크: simulation.h(패치 적용된 업스트림)가 있어야 컴파일 가능.
    # 없으면 실패가 아니라 not-run으로 정직하게 남긴다.
    if os.path.exists(os.path.join(tools, "particle_sim_check.cpp")):
        suites.append({"id": "cpp:particle-sim", "kind": "cpp",
                       "grade": "offline-numeric", "tier": "full",
                       "path": os.path.join(tools, "particle_sim_check.cpp")})
    return suites


# ---------------------------------------------------------------- static checks
def check_patches():
    """호스트 패치 스택: 번호 연속, 비어 있지 않음, diff 형식."""
    pdir = os.path.join(ROOT, "host", "patches")
    files = sorted(f for f in os.listdir(pdir) if f.endswith(".patch")) \
        if os.path.isdir(pdir) else []
    failures, checks = [], 0
    nums = []
    for f in files:
        checks += 1
        m = re.match(r"(\d{4})-", f)
        if not m:
            failures.append({"test": f, "detail": "NNNN- 접두사 없음"})
            continue
        nums.append(int(m.group(1)))
        body = open(os.path.join(pdir, f), encoding="utf-8", errors="replace").read()
        if len(body) < 100 or ("diff --git" not in body and "--- " not in body):
            failures.append({"test": f, "detail": "빈 패치이거나 diff 형식 아님"})
    if nums and nums != list(range(nums[0], nums[0] + len(nums))):
        failures.append({"test": "patch-numbering",
                         "detail": f"번호 비연속: {nums}"})
    return checks, failures


def check_catalog():
    """카탈로그 인덱스 내부 정합성 (개수 합, 항목 수, pending)."""
    path = os.path.join(ROOT, "catalog", "catalog-index.json")
    if not os.path.exists(path):
        return 0, [{"test": "catalog-index", "detail": "파일 없음"}]
    d = json.load(open(path, encoding="utf-8"))
    failures, checks = [], 0
    kinds_sum = sum(k["count"] for k in d.get("kinds", []))
    checks += 1
    if kinds_sum != d["counts"]["total"]:
        failures.append({"test": "kinds-sum",
                         "detail": f"kinds 합 {kinds_sum} != total {d['counts']['total']}"})
    checks += 1
    if len(d.get("entries", [])) != d["counts"]["total"]:
        failures.append({"test": "entries-count",
                         "detail": f"entries {len(d.get('entries', []))} != total {d['counts']['total']}"})
    checks += 1
    if d["counts"].get("pending", 0) != 0:
        failures.append({"test": "pending",
                         "detail": f"pending {d['counts']['pending']} (0이어야 함)"})
    ids = [e.get("id") for e in d.get("entries", [])]
    checks += 1
    if len(set(ids)) != len(ids):
        failures.append({"test": "duplicate-ids", "detail": "카탈로그 ID 중복"})
    return checks, failures


def check_render_json():
    """render/*.json 리포트가 깨지지 않았는지 (과거 검증 증거 보존 확인)."""
    rdir = os.path.join(ROOT, "render")
    failures, checks = [], 0
    if os.path.isdir(rdir):
        for f in sorted(os.listdir(rdir)):
            if f.endswith(".json"):
                checks += 1
                try:
                    json.load(open(os.path.join(rdir, f), encoding="utf-8"))
                except Exception as e:  # noqa: BLE001
                    failures.append({"test": f, "detail": f"JSON 파싱 실패: {e}"})
    return checks, failures


# ---------------------------------------------------------------- runners
def run_cmd(argv, timeout):
    t0 = time.time()
    try:
        p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout + p.stderr, time.time() - t0, False
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return None, out + "\nTimeoutExpired", time.time() - t0, True
    except FileNotFoundError as e:
        return None, f"FileNotFoundError: {e}", time.time() - t0, False


def run_suite(suite, timeout):
    """반환: dict(status: pass|fail|not-run, tests, failures[], seconds, tail)"""
    kind = suite["kind"]
    if kind == "static":
        t0 = time.time()
        try:
            checks, failures = suite["fn"]()
        except Exception as e:  # noqa: BLE001
            return {"status": "fail", "tests": 0, "seconds": time.time() - t0,
                    "failures": [{"test": suite["id"], "category": classify(repr(e)),
                                  "detail": repr(e)[:500]}],
                    "tail": repr(e)[-2000:]}
        for f in failures:
            f.setdefault("category", "assertion")
        return {"status": "fail" if failures else "pass", "tests": checks,
                "seconds": time.time() - t0, "failures": failures, "tail": ""}

    if kind == "unittest":
        rc, out, secs, timed = run_cmd(
            [sys.executable, "-m", "unittest", "discover", "-s", suite["dir"], "-v"],
            timeout)
        m = re.search(r"Ran (\d+) tests?", out)
        tests = int(m.group(1)) if m else 0
        failures = []
        for name in re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M):
            # 해당 테스트 블록의 마지막 줄을 상세로
            block = re.search(rf"^(?:FAIL|ERROR): {re.escape(name)}.*?(?=^={10,}|^Ran |\Z)",
                              out, re.M | re.S)
            detail = (block.group(0).strip().splitlines()[-1] if block else "")[:500]
            failures.append({"test": name, "category": classify(block.group(0) if block else out),
                             "detail": detail})
        if rc != 0 and not failures:
            failures.append({"test": suite["id"], "category": classify(out),
                             "detail": f"exit={rc}, Ran={tests}"})
        return {"status": "pass" if rc == 0 and not failures else "fail",
                "tests": tests, "seconds": secs, "failures": failures,
                "tail": out[-3000:]}

    if kind == "py-script":
        rc, out, secs, timed = run_cmd([sys.executable, suite["path"]], timeout)
        passes = len(re.findall(r"^PASS ", out, re.M))
        fails = re.findall(r"^FAIL (\S+.*)$", out, re.M)
        failures = [{"test": f.split()[0], "category": classify(out), "detail": f[:500]}
                    for f in fails]
        if rc != 0 and not failures:
            failures.append({"test": suite["id"], "category": classify(out),
                             "detail": f"exit={rc}"})
        return {"status": "pass" if rc == 0 and not failures else "fail",
                "tests": passes + len(fails), "seconds": secs,
                "failures": failures, "tail": out[-3000:]}

    if kind == "node":
        if not shutil.which("node"):
            return {"status": "not-run", "tests": 0, "seconds": 0, "failures": [],
                    "tail": "", "reason": "node 없음 (environment-missing)"}
        rc, out, secs, timed = run_cmd(["node"] + suite["argv"], timeout)
        if rc != 0 and re.search(r"Cannot find module|canvaskit", out, re.I) \
                and "pass" not in out.lower():
            return {"status": "not-run", "tests": 0, "seconds": secs, "failures": [],
                    "tail": out[-2000:], "reason": "의존성 없음: " + out.strip().splitlines()[-1][:300]}
        failures = []
        if rc != 0:
            failures.append({"test": suite["id"], "category": classify(out),
                             "detail": f"exit={rc}: " + out.strip().splitlines()[-1][:400]})
        return {"status": "pass" if rc == 0 else "fail", "tests": 1,
                "seconds": secs, "failures": failures, "tail": out[-3000:]}

    if kind == "cpp":
        # simulation.h는 패치 적용된 업스트림 트리에만 있다. 탐색 후 없으면 not-run.
        header = None
        for cand in [os.path.expanduser("~/workspace/absentmotion-editor"),
                     os.path.join(ROOT, "host", "upstream")]:
            for dirpath, _dirs, files in os.walk(cand) if os.path.isdir(cand) else []:
                if "simulation.h" in files:
                    header = dirpath
                    break
            if header:
                break
        if not header or not shutil.which("g++"):
            return {"status": "not-run", "tests": 0, "seconds": 0, "failures": [],
                    "tail": "",
                    "reason": "simulation.h(패치 적용 업스트림) 또는 g++ 없음 — "
                              "CI/업스트림 체크아웃 필요 (environment-missing)"}
        exe = os.path.join(VERIFY_DIR, "particle_sim_check.bin")
        rc, out, secs, timed = run_cmd(
            ["g++", "-std=c++17", "-O2", "-I", header, suite["path"], "-o", exe], timeout)
        if rc != 0:
            return {"status": "fail", "tests": 0, "seconds": secs, "tail": out[-3000:],
                    "failures": [{"test": "compile", "category": "syntax-compile",
                                  "detail": out.strip().splitlines()[-1][:400]}]}
        rc2, out2, secs2, _ = run_cmd([exe], timeout)
        fails = re.findall(r"^FAIL (\S+.*)$", out2, re.M)
        return {"status": "pass" if rc2 == 0 else "fail",
                "tests": len(re.findall(r"^PASS ", out2, re.M)) + len(fails),
                "seconds": secs + secs2, "tail": out2[-3000:],
                "failures": [{"test": f.split()[0], "category": classify(out2),
                              "detail": f[:500]} for f in fails]}

    return {"status": "not-run", "tests": 0, "seconds": 0, "failures": [],
            "tail": "", "reason": f"알 수 없는 kind {kind}"}


# ---------------------------------------------------------------- registry
def load_registry():
    if os.path.exists(REGISTRY_PATH):
        return json.load(open(REGISTRY_PATH, encoding="utf-8"))
    return {"format": 1, "entries": []}


def save_registry(reg):
    os.makedirs(VERIFY_DIR, exist_ok=True)
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
        f.write("\n")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--full", action="store_true", help="Node/CanvasKit·C++ 체크 포함")
    ap.add_argument("--list", action="store_true", help="스위트 목록만 출력")
    ap.add_argument("--only", default="", help="쉼표 구분 부분 문자열 필터")
    ap.add_argument("--timeout", type=int, default=600, help="스위트당 초 (기본 600)")
    ap.add_argument("--update-registry", action="store_true",
                    help="새 실패를 known-failure로 등록하고, 사라진 실패를 fixed로 표시")
    args = ap.parse_args()

    suites = discover()
    if args.only:
        keys = [k.strip() for k in args.only.split(",") if k.strip()]
        suites = [s for s in suites if any(k in s["id"] for k in keys)]
    if args.list:
        for s in suites:
            print(f"{s['tier']:5s} {s['grade']:16s} {s['id']}")
        return 0
    if not args.full:
        suites = [s for s in suites if s["tier"] == "quick"]

    os.makedirs(VERIFY_DIR, exist_ok=True)
    reg = load_registry()
    known = {(e["suite"], e["test"]): e for e in reg["entries"]
             if e.get("status") == "known-failure"}
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    stamp = now.strftime("%Y-%m-%dT%H:%M:%S+09:00")

    results, new_failures, known_failures, seen_keys = [], [], [], set()
    for suite in suites:
        print(f"[....] {suite['id']} 실행 중 (상한 {args.timeout}s)", flush=True)
        r = run_suite(suite, args.timeout)
        r = {"id": suite["id"], "grade": suite["grade"], "tier": suite["tier"], **r}
        r["seconds"] = round(r["seconds"], 2)
        results.append(r)
        mark = {"pass": "PASS", "fail": "FAIL", "not-run": "NOT-RUN"}[r["status"]]
        extra = f" — {r['reason']}" if r["status"] == "not-run" else ""
        print(f"[{mark}] {r['id']} ({r['grade']}, tests={r['tests']}, {r['seconds']}s){extra}")
        for f in r["failures"]:
            key = (r["id"], f["test"])
            seen_keys.add(key)
            entry = {"suite": r["id"], "test": f["test"],
                     "category": f.get("category", "unknown"),
                     "detail": f.get("detail", "")}
            (known_failures if key in known else new_failures).append(entry)
            tag = "known" if key in known else "NEW"
            print(f"       [{tag}/{entry['category']}] {f['test']}: {entry['detail'][:160]}")

    # 레지스트리에 있는데 이번에 안 실패한 known 항목 = 고쳐졌을 가능성.
    # 단, 이번 실행에 포함되지 않은 스위트(full 미실행 등)는 판정하지 않는다.
    ran_ids = {r["id"] for r in results if r["status"] != "not-run"}
    possibly_fixed = [e for (sid, test), e in known.items()
                      if sid in ran_ids and (sid, test) not in seen_keys]

    if args.update_registry:
        for nf in new_failures:
            reg["entries"].append({**nf, "status": "known-failure",
                                   "first_seen": stamp, "last_seen": stamp,
                                   "note": "verify_all --update-registry로 등록. "
                                           "원인과 수정 계획을 note에 적을 것."})
        for e in reg["entries"]:
            key = (e["suite"], e["test"])
            if key in seen_keys:
                e["last_seen"] = stamp
            elif e.get("status") == "known-failure" and e["suite"] in ran_ids:
                e["status"] = "fixed"
                e["fixed_at"] = stamp
        save_registry(reg)
        print(f"registry 갱신: +{len(new_failures)} known, "
              f"{len(possibly_fixed)} fixed 표시")

    totals = {
        "suites": len(results),
        "pass": sum(r["status"] == "pass" for r in results),
        "fail": sum(r["status"] == "fail" for r in results),
        "not_run": sum(r["status"] == "not-run" for r in results),
        "tests": sum(r["tests"] for r in results),
        "new_failures": len(new_failures),
        "known_failures": len(known_failures),
        "possibly_fixed": len(possibly_fixed),
    }
    report = {
        "generated_at": stamp,
        "mode": "full" if args.full else "quick",
        "grades_note": "이 리포트는 static/offline-numeric/offline-render 등급만 "
                       "포함한다. Kotlin/C++ 호스트 컴파일과 디바이스 렌더는 "
                       "CI·실기기 검증이 따로 필요하며 여기서 통과로 치지 않는다.",
        "totals": totals,
        "suites": [{k: v for k, v in r.items() if k != "tail"} | {"tail": r["tail"]}
                   for r in results],
        "new_failures": new_failures,
        "known_failures": known_failures,
        "possibly_fixed": [{"suite": e["suite"], "test": e["test"]}
                           for e in possibly_fixed],
    }
    dated = os.path.join(VERIFY_DIR, f"report-{now.strftime('%Y%m%d-%H%M%S')}.json")
    for path in [dated, os.path.join(VERIFY_DIR, "latest.json")]:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
            fh.write("\n")

    md = [f"# 검증 리포트 {stamp} ({report['mode']})", "",
          f"> {report['grades_note']}", "",
          f"- 스위트 {totals['suites']}개: 통과 {totals['pass']} / "
          f"실패 {totals['fail']} / 미실행 {totals['not_run']}",
          f"- 테스트 합계 {totals['tests']}개, 새 실패 {totals['new_failures']}개, "
          f"알려진 실패 {totals['known_failures']}개, "
          f"고쳐진 것으로 보이는 항목 {totals['possibly_fixed']}개", "",
          "| 스위트 | 등급 | 상태 | 테스트 | 초 |", "|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['id']} | {r['grade']} | {r['status']} | {r['tests']} | {r['seconds']} |")
    if new_failures or known_failures:
        md += ["", "## 실패", ""]
        for tag, lst in [("NEW", new_failures), ("known", known_failures)]:
            for f in lst:
                md.append(f"- [{tag}/{f['category']}] `{f['suite']}` {f['test']}: {f['detail']}")
    not_run = [r for r in results if r["status"] == "not-run"]
    if not_run:
        md += ["", "## 미실행 (통과 아님)", ""]
        for r in not_run:
            md.append(f"- `{r['id']}`: {r.get('reason', '')}")
    with open(os.path.join(VERIFY_DIR, "latest.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")

    print(f"\n합계: 스위트 {totals['suites']} (통과 {totals['pass']}/실패 "
          f"{totals['fail']}/미실행 {totals['not_run']}), 테스트 {totals['tests']}개, "
          f"새 실패 {totals['new_failures']}, 알려진 실패 {totals['known_failures']}")
    print(f"리포트: {os.path.relpath(dated, ROOT)}, verify/latest.md")
    return 1 if new_failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        print(f"verify_all 자체 오류: {e!r}", file=sys.stderr)
        sys.exit(2)
