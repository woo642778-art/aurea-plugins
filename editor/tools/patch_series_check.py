#!/usr/bin/env python3
"""patch_series_check.py — 호스트 패치 시리즈 정합성 검증 (업스트림 무실행).

배경: 패치 0001~0044를 깨끗한 AbsentMotion v5.7.1 체크아웃에 순서대로
적용하는 전체 재실행은 upstream 체크아웃 실행위험 검사에 걸려 not-run
상태다 (editor/STATE.md). 이 체크는 upstream을 읽지도, 복사하지도,
실행하지도 않고 패치 파일 자체만으로 검증 가능한 범위를 최대한
검증한다. verify_all.py가 tools/*_check.py를 자동 발견하므로 별도
편입 작업 없이 빠른 등급 스위트로 들어간다.

검증하는 것:
  1. 번호 연속성: NNNN- 접두사, 0001부터 빈틈·중복 없이 연속.
  2. 엄격한 unified-diff 파싱: 섹션/확장헤더/---/+++/헝크 헤더 형식,
     헝크 본문 줄 수와 선언 카운트(old/new) 정확 일치, 본문 접두사,
     헝크 좌표의 단조 증가·비중첩, new_start = old_start+누적델타
     공식, 경로 안전성(절대경로·.. 금지), 패치 내 동일 파일 섹션 중복
     금지, plain 섹션(diff --git 없음, 패치 0032) 지원.
  3. 부분 적용 시뮬레이션 (git apply 의미론): 파일 상태를 메모리에서
     순서대로 적용하되, 헝크는 명시된 줄 번호가 아니라 old 쪽
     컨텍스트가 실제로 일치하는 위치를 탐색해 적용한다. 이 시리즈는
     병렬 배치로 같은 베이스에서 생성된 패치가 섞여 있어(예:
     strings.xml old 해시 73c6bc1이 0025~0029에 반복) 명시 좌표와
     실제 적용 위치가 어긋나는 헝크가 존재하며, 실제 git apply도
     오프셋 탐색으로 이를 흡수한다. 오프셋 적용 헝크 수·최대 오프셋·
     모호한(복수 위치 일치) 헝크를 수치로 보고한다. 패치가 생성한
     파일은 내용이 전부 알려져 컨텍스트가 바이트 단위로 대조되고,
     거기서 컨텍스트를 못 찾으면 실제 적용 실패와 동급이라 FAIL이다.
     업스트림 파일은 처음 닿는 헝크의 old 쪽을 "가정"으로 받아들이되,
     이후 패치가 알려진 영역(이전 패치가 추가한 줄 포함)과 겹치면
     대조된다. 생성-삭제-재생성, 삭제 후 수정, 존재하는 파일 재생성
     같은 생명주기 위반을 잡는다.
  4. index 해시 진단: 같은 파일의 연속 섹션에서 이전 new 해시와 다음
     old 해시의 호환성, 내용이 전부 알려진 시점의 git blob SHA-1
     대조를 수행한다. 단 apply.sh의 git apply는 --3way/--index가 없어
     index 줄을 무시하므로, 체인 단절·blob 불일치는 적용 실패가
     아니다(병렬 생성의 흔적). 그래서 기본은 FAIL이 아닌 수치화된
     진단(INFO)으로 보고하고, --strict-index를 주면 FAIL로 승격한다.
     구조적 위반(생성 섹션 old 해시 비영 등)은 항상 FAIL이다. index
     없는 섹션(0015/0032/0033/0043 등)은 검증 불가 구간(gap)으로
     세어 보고한다 — 통과로 치지 않는다.
  5. 내장 사본 바이트 동일성: 시뮬레이션 최종 내용과 현재 소스
     (aecompat/hostemu/native/{x86_64,pe_pf}.{cpp,h})를 바이트 비교.
     x86_64는 0036 생성본이 최종본, pe_pf는 0036 생성→0042→0043
     델타 적용본이 최종본이다.
  6. 음성 대조군: 합성 패치로 카운트 오류·컨텍스트 불일치·해시 체인
     단절·번호 공백 등을 실제로 거부하는지 매 실행마다 확인한다.
     (체크가 실패를 잡을 수 있는지 증명하지 않으면 통과는 무의미하다.)

검증하지 못하는 것 (한계, 통과로 치지 않음):
  - 업스트림 v5.7.1 실제 내용과의 대조: 파일이 처음 닿는 헝크의
    컨텍스트가 실제 업스트림과 같은지, 파일 존재 여부, 헝크 밖 영역,
    파일 전체 길이는 이 체크로 알 수 없다. 즉 "깨끗한 v5.7.1에
    git apply가 성공한다"는 여전히 not-run이다.
  - 컴파일(Kotlin/C++), 링크, 디바이스 렌더. 패치가 정합해도 빌드가
    되는 것은 아니다.
  - index 해시가 없는 구간의 내용 연속성(위 gap으로 수치화).
  - 바이너리 패치/rename/copy는 현재 시리즈에 없어 파서가 명시적으로
    거부한다(조용히 통과시키지 않음). 생기면 파서를 확장할 것.

출력 규약: verify_all의 py-script 규약대로 "PASS <이름>: ..." /
"FAIL <이름>: ..." 줄, 실패 시 종료 코드 1. INFO 줄은 수치·한계 보고.
"""
import argparse
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # editor/
DEFAULT_PATCH_DIR = os.path.join(ROOT, "host", "patches")

# 패치 최종 내용이 현재 소스와 바이트 동일해야 하는 내장 사본.
# 키: 패치 안 경로(업스트림 트리 기준), 값: editor/ 기준 소스 경로.
MIRRORS = {
    # 필수: 0036 내장 x86_64, 0036 생성→0042→0043 델타의 pe_pf
    "shared/cpp/ae_hostemu/x86_64.cpp": "aecompat/hostemu/native/x86_64.cpp",
    "shared/cpp/ae_hostemu/x86_64.h": "aecompat/hostemu/native/x86_64.h",
    "shared/cpp/ae_hostemu/pe_pf.cpp": "aecompat/hostemu/native/pe_pf.cpp",
    "shared/cpp/ae_hostemu/pe_pf.h": "aecompat/hostemu/native/pe_pf.h",
    # 2026-12-30 실측에서 바이트 일치가 확인돼 승격한 사본들.
    # 의도적으로 갈라지게 되면 이 표에서 conscious하게 제거할 것.
    "shared/cpp/ae_hostemu_jni.cpp":
        "aecompat/hostemu/native/ae_hostemu_jni.cpp",
    "shared/cpp/ae_native_effect.cpp":
        "aecompat/hostemu/native/ae_native_effect.cpp",
    "shared/cpp/ae_native_effect.h":
        "aecompat/hostemu/native/ae_native_effect.h",
    "shared/assets/aecompat/ae_dom.js": "aecompat/extendscript/ae_dom.js",
    "shared/assets/aecompat/csinterface.js": "aecompat/cep/csinterface.js",
    "shared/assets/aecompat/scriptui.js":
        "aecompat/extendscript/scriptui.js",
    "shared/assets/panels/panel_shim.js": "tools/panel_shim.js",
}

HUNK_RE = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")
INDEX_RE = re.compile(r"^index ([0-9a-f]{4,40})\.\.([0-9a-f]{4,40})(?: (\d{6}))?$")
PATCH_NAME_RE = re.compile(r"^(\d{4})-.+\.patch$")


class Hunk:
    __slots__ = ("old_start", "old_count", "new_start", "new_count",
                 "lines", "no_newline_old", "no_newline_new")

    def __init__(self, old_start, old_count, new_start, new_count):
        self.old_start = old_start
        self.old_count = old_count
        self.new_start = new_start
        self.new_count = new_count
        self.lines = []  # list[(tag:str, content:bytes)] tag in ' +-'
        self.no_newline_old = False
        self.no_newline_new = False

    def old_lines(self):
        return [c for t, c in self.lines if t in " -"]

    def new_lines(self):
        return [c for t, c in self.lines if t in " +"]


class Section:
    __slots__ = ("patch", "old_path", "new_path", "index_old", "index_new",
                 "new_file", "deleted_file", "plain", "hunks")

    def __init__(self, patch):
        self.patch = patch
        self.old_path = None
        self.new_path = None
        self.index_old = None
        self.index_new = None
        self.new_file = False
        self.deleted_file = False
        self.plain = False
        self.hunks = []

    @property
    def path(self):
        return self.new_path if self.new_path != "/dev/null" else self.old_path

    @property
    def kind(self):
        if self.new_file or self.old_path == "/dev/null":
            return "create"
        if self.deleted_file or self.new_path == "/dev/null":
            return "delete"
        # plain 섹션(0032)은 /dev/null 없이 -0,0 / +0,0 으로 생성/삭제 표시
        if self.hunks and all(h.old_count == 0 for h in self.hunks) \
                and self.hunks[0].old_start == 0:
            return "create"
        if self.hunks and all(h.new_count == 0 for h in self.hunks) \
                and self.hunks[0].new_start == 0:
            return "delete"
        return "modify"


def _check_path(path, patch, errors):
    if path == "/dev/null":
        return
    if not path or path.startswith("/") or "\\" in path or "\x00" in path:
        errors.append(f"{patch}: unsafe path {path!r}")
        return
    parts = path.split("/")
    if any(p in ("", ".", "..") for p in parts):
        errors.append(f"{patch}: unsafe path component in {path!r}")


def _strip_prefix(raw, patch, errors):
    """---/+++ 경로에서 a/ b/ 접두사를 벗긴다. /dev/null은 그대로."""
    if raw == "/dev/null":
        return raw
    if raw.startswith(("a/", "b/")):
        return raw[2:]
    errors.append(f"{patch}: path without a/ b/ prefix: {raw!r}")
    return raw


def parse_patch(name, data):
    """패치 바이트를 엄격히 파싱한다. 반환: (sections, errors, warnings)."""
    sections, errors, warnings = [], [], []
    if not data:
        return sections, [f"{name}: empty patch file"], warnings
    if not data.endswith(b"\n"):
        errors.append(f"{name}: patch file does not end with newline")
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    i, n = 0, len(lines)
    seen_paths = set()

    while i < n:
        line = lines[i]
        sec = Section(name)
        if line.startswith(b"diff --git "):
            rest = line[len(b"diff --git "):].decode("utf-8", "replace")
            m = re.match(r"^a/(.+) b/(.+)$", rest)
            if not m or '"' in rest:
                errors.append(f"{name}: malformed/quoted diff --git line: {rest!r}")
                break
            git_old, git_new = m.group(1), m.group(2)
            i += 1
            # 확장 헤더
            while i < n and not lines[i].startswith((b"--- ", b"diff --git ")):
                h = lines[i].decode("utf-8", "replace")
                if h.startswith("index "):
                    im = INDEX_RE.match(h)
                    if not im:
                        errors.append(f"{name}: malformed index line: {h!r}")
                    else:
                        sec.index_old, sec.index_new = im.group(1), im.group(2)
                elif h.startswith("new file mode "):
                    sec.new_file = True
                elif h.startswith("deleted file mode "):
                    sec.deleted_file = True
                elif h.startswith(("old mode ", "new mode ")):
                    pass  # 모드 변경만 있는 섹션 허용
                elif h.startswith(("rename ", "copy ", "similarity ",
                                   "dissimilarity ", "GIT binary",
                                   "Binary files")):
                    errors.append(
                        f"{name}: unsupported section header {h!r} "
                        f"(parser must be extended, not silently passed)")
                else:
                    errors.append(f"{name}: unknown extended header: {h!r}")
                i += 1
            if i >= n or lines[i].startswith(b"diff --git "):
                # 헝크 없는 섹션(모드 변경 등): 경로만 기록
                sec.old_path, sec.new_path = git_old, git_new
                sections.append(sec)
                continue
        elif line.startswith(b"--- "):
            sec.plain = True
            git_old = git_new = None
        else:
            errors.append(
                f"{name}: stray line outside section at line {i + 1}: "
                f"{line[:80]!r}")
            break

        # --- / +++ 쌍
        if not lines[i].startswith(b"--- "):
            errors.append(f"{name}: expected --- line at line {i + 1}")
            break
        raw_old = lines[i][4:].decode("utf-8", "replace").split("\t")[0]
        i += 1
        if i >= n or not lines[i].startswith(b"+++ "):
            errors.append(f"{name}: expected +++ line at line {i + 1}")
            break
        raw_new = lines[i][4:].decode("utf-8", "replace").split("\t")[0]
        i += 1
        sec.old_path = _strip_prefix(raw_old, name, errors)
        sec.new_path = _strip_prefix(raw_new, name, errors)
        _check_path(sec.old_path, name, errors)
        _check_path(sec.new_path, name, errors)
        if not sec.plain:
            if sec.old_path != "/dev/null" and sec.old_path != git_old:
                errors.append(f"{name}: --- path {sec.old_path!r} != "
                              f"diff --git a/ path {git_old!r}")
            if sec.new_path != "/dev/null" and sec.new_path != git_new:
                errors.append(f"{name}: +++ path {sec.new_path!r} != "
                              f"diff --git b/ path {git_new!r}")
            if sec.new_file and sec.old_path != "/dev/null":
                errors.append(f"{name}: new file but --- is not /dev/null: "
                              f"{sec.path}")
            if sec.deleted_file and sec.new_path != "/dev/null":
                errors.append(f"{name}: deleted file but +++ is not "
                              f"/dev/null: {sec.path}")
        if sec.path in seen_paths:
            errors.append(f"{name}: duplicate section for {sec.path} "
                          f"in one patch (merge the sections)")
        seen_paths.add(sec.path)

        # 헝크들
        while i < n and lines[i].startswith(b"@@ "):
            hm = HUNK_RE.match(lines[i])
            if not hm:
                errors.append(f"{name}: malformed hunk header at line "
                              f"{i + 1}: {lines[i][:80]!r}")
                i += 1
                break
            old_start = int(hm.group(1))
            old_count = int(hm.group(2)) if hm.group(2) is not None else 1
            new_start = int(hm.group(3))
            new_count = int(hm.group(4)) if hm.group(4) is not None else 1
            hunk = Hunk(old_start, old_count, new_start, new_count)
            i += 1
            need_old, need_new = old_count, new_count
            while need_old > 0 or need_new > 0:
                if i >= n:
                    errors.append(f"{name}: {sec.path} hunk @@ -{old_start},"
                                  f"{old_count} +{new_start},{new_count} @@ "
                                  f"truncated (still need old={need_old} "
                                  f"new={need_new})")
                    break
                bl = lines[i]
                if bl.startswith(b"\\"):
                    if bl != b"\\ No newline at end of file":
                        errors.append(f"{name}: unknown backslash line: "
                                      f"{bl[:60]!r}")
                    elif not hunk.lines:
                        errors.append(f"{name}: {sec.path} '\\ No newline' "
                                      f"with no preceding body line")
                    else:
                        tag = hunk.lines[-1][0]
                        if tag in " -":
                            hunk.no_newline_old = True
                        if tag in " +":
                            hunk.no_newline_new = True
                    i += 1
                    continue
                if bl == b"":
                    # 접두사 없는 빈 줄: git apply는 빈 컨텍스트로 받는다.
                    # 허용하되 세어서 보고한다(생성 diff는 ' ' 한 칸을 쓴다).
                    warnings.append(f"{name}: {sec.path} empty body line "
                                    f"treated as empty context")
                    tag, content = " ", b""
                elif bl[:1] in (b" ", b"+", b"-"):
                    tag, content = bl[:1].decode(), bl[1:]
                else:
                    errors.append(
                        f"{name}: {sec.path} hunk body line without "
                        f"' '/'+'/'-' prefix at line {i + 1}: {bl[:60]!r} "
                        f"(counts still need old={need_old} new={need_new})")
                    break
                if tag in " -":
                    need_old -= 1
                if tag in " +":
                    need_new -= 1
                if need_old < 0 or need_new < 0:
                    errors.append(f"{name}: {sec.path} hunk body exceeds "
                                  f"declared counts @@ -{old_start},"
                                  f"{old_count} +{new_start},{new_count} @@")
                    break
                hunk.lines.append((tag, content))
                i += 1
            # 카운트 충족 직후의 '\ No newline' 마커
            if i < n and lines[i] == b"\\ No newline at end of file" \
                    and hunk.lines:
                tag = hunk.lines[-1][0]
                if tag in " -":
                    hunk.no_newline_old = True
                if tag in " +":
                    hunk.no_newline_new = True
                i += 1
            if not any(t in "+-" for t, _ in hunk.lines):
                warnings.append(f"{name}: {sec.path} context-only hunk "
                                f"@@ -{old_start},{old_count} @@")
            sec.hunks.append(hunk)

        if not sec.hunks:
            errors.append(f"{name}: section for {sec.path} has no hunks")
        _validate_section_coords(sec, errors)
        sections.append(sec)

    if not sections and not errors:
        errors.append(f"{name}: no sections parsed")
    return sections, errors, warnings


def _validate_section_coords(sec, errors):
    """헝크 좌표: 단조 증가·비중첩, new_start 공식, 0 카운트 규약."""
    delta = 0
    prev_old_end = 0  # 0-based exclusive end of previous old range
    for h in sec.hunks:
        if h.old_count == 0:
            if h.old_start < 0:
                errors.append(f"{sec.patch}: {sec.path} bad old_start 0-count")
            old_pos = h.old_start  # 삽입 위치(0-based): old_start 줄 뒤
        else:
            if h.old_start < 1:
                errors.append(f"{sec.patch}: {sec.path} old_start "
                              f"{h.old_start} with count {h.old_count}")
            old_pos = h.old_start - 1
        if old_pos < prev_old_end:
            errors.append(f"{sec.patch}: {sec.path} hunks overlap or go "
                          f"backwards at @@ -{h.old_start},{h.old_count} @@")
        # new_start 공식: new 0-based 위치 = old 위치 + 이전 헝크 델타 합
        new_pos = old_pos + delta
        expect_new_start = new_pos + 1 if h.new_count > 0 else new_pos
        if h.new_start != expect_new_start:
            errors.append(
                f"{sec.patch}: {sec.path} hunk @@ -{h.old_start},"
                f"{h.old_count} +{h.new_start},{h.new_count} @@ new_start "
                f"should be {expect_new_start} by cumulative delta {delta}")
        if h.new_count > 0 and h.new_start < 1:
            errors.append(f"{sec.patch}: {sec.path} new_start "
                          f"{h.new_start} with count {h.new_count}")
        prev_old_end = old_pos + h.old_count
        delta += h.new_count - h.old_count
    kind = sec.kind
    if kind == "create" and any(h.old_count for h in sec.hunks):
        errors.append(f"{sec.patch}: {sec.path} create section with "
                      f"non-zero old_count")
    if kind == "delete" and any(h.new_count for h in sec.hunks):
        errors.append(f"{sec.patch}: {sec.path} delete section with "
                      f"non-zero new_count")


class FileState:
    __slots__ = ("lines", "exact", "alive", "seen", "final_newline",
                 "last_new_hash", "hash_gap", "touches", "created_by")

    def __init__(self):
        self.lines = []        # list[bytes|None]; None = 미지의 업스트림 줄
        self.exact = False     # 전체 길이·내용을 아는가 (생성 파일)
        self.alive = None      # None=미지(업스트림 가정), True, False=삭제됨
        self.seen = False
        self.final_newline = True
        self.last_new_hash = None
        self.hash_gap = False  # index 없는 섹션이 끼어 체인 검증 불가
        self.touches = []      # [(patch, kind)]
        self.created_by = None

    def fully_known(self):
        return self.exact and all(l is not None for l in self.lines)

    def content(self):
        if not self.lines:
            return b""
        body = b"\n".join(self.lines)
        return body + b"\n" if self.final_newline else body


def _blob_hash(content):
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\x00"
                        + content).hexdigest()


def _hash_compatible(a, b):
    """약식 해시 접두사 호환. 0 해시는 별도 처리."""
    n = min(len(a), len(b))
    return a[:n] == b[:n]


def _find_hunk_position(st, old_lines, expected_pos):
    """git apply식 컨텍스트 탐색.

    반환: (pos, verified, assumed, ambiguous, found)
    - pos: 적용 위치(0-based). found=False면 expected_pos를 그대로 반환.
    - verified: 알려진 슬롯과 일치한 old 줄 수, assumed: 미지 슬롯 수.
    - ambiguous: 선택 위치와 동등하게 일치하는 다른 후보 수
      (부분 파일에서는 앵커 기반이라 과소평가될 수 있음).
    """
    if not old_lines:
        return expected_pos, 0, 0, 0, True
    n = len(st.lines)
    # 앵커: 알려진 내용에서 가장 드물게 나타나는 old 줄
    pos_index = {}
    for idx, line in enumerate(st.lines):
        if line is not None:
            pos_index.setdefault(line, []).append(idx)
    anchor_i, anchor_positions = None, None
    for j, line in enumerate(old_lines):
        occ = pos_index.get(line, [])
        if occ and (anchor_positions is None
                    or len(occ) < len(anchor_positions)):
            anchor_i, anchor_positions = j, occ
            if len(occ) == 1:
                break
    candidates = {expected_pos}
    if anchor_positions:
        for p in anchor_positions:
            cand = p - anchor_i
            if cand >= 0:
                candidates.add(cand)

    def evaluate(p):
        verified = assumed = mismatches = 0
        for j, expect in enumerate(old_lines):
            idx = p + j
            cur = st.lines[idx] if 0 <= idx < n else None
            if cur is None:
                assumed += 1
            elif cur == expect:
                verified += 1
            else:
                mismatches += 1
        return verified, assumed, mismatches

    scored = [(p,) + evaluate(p) for p in candidates if p >= 0]
    good = [s for s in scored if s[3] == 0 and s[1] > 0]
    if good:
        # 가장 많이 검증되고, 명시 좌표에 가장 가까운 위치 (git apply 근사)
        good.sort(key=lambda s: (-s[1], abs(s[0] - expected_pos), s[0]))
        best = good[0]
        ambiguous = sum(1 for s in good[1:] if s[1] == best[1])
        return best[0], best[1], best[2], ambiguous, True
    # 알려진 슬롯과 하나도 안 겹치는 경우: 명시 좌표를 가정으로 수용
    exp = evaluate(expected_pos) if expected_pos >= 0 else (0, 0, 1)
    if exp[2] == 0:
        return expected_pos, exp[0], exp[1], 0, True
    return expected_pos, exp[0], exp[1], 0, False


def simulate(patch_list, strict_index=False):
    """[(patch_name, sections), ...]를 순서대로 부분 적용한다.

    반환: (states, errors, stats, diagnostics)
    errors는 실제 적용 실패와 동급인 것만, diagnostics는 index 체인
    단절·오프셋 적용 등 적용은 되지만 기록할 가치가 있는 것들이다.
    strict_index=True면 index 진단을 errors로 승격한다.
    """
    states, errors, diagnostics = {}, [], []
    stats = {
        "sections": 0, "hunks": 0, "added": 0, "deleted": 0, "context": 0,
        "old_side_lines": 0, "verified_old_lines": 0,
        "assumed_old_lines": 0, "creates": 0, "modifies": 0, "deletes": 0,
        "chain_links_checked": 0, "chain_breaks": 0, "chain_gaps": 0,
        "blob_hashes_checked": 0, "blob_hash_mismatches": 0,
        "plain_sections": 0, "no_index_sections": 0,
        "hunks_at_stated_pos": 0, "hunks_offset": 0, "max_abs_offset": 0,
        "ambiguous_hunks": 0, "unresolved_context_hunks": 0,
        "pure_insertion_hunks": 0, "offset_hunks_weak": 0,
    }
    offset_hunks = []

    def index_diag(msg):
        (errors if strict_index else diagnostics).append(msg)

    for patch_name, sections in patch_list:
        for sec in sections:
            stats["sections"] += 1
            stats["hunks"] += len(sec.hunks)
            if sec.plain:
                stats["plain_sections"] += 1
            path = sec.path
            st = states.setdefault(path, FileState())
            kind = sec.kind
            stats[{"create": "creates", "modify": "modifies",
                   "delete": "deletes"}[kind]] += 1

            # --- 생명주기
            if kind == "create":
                if st.alive is True:
                    errors.append(f"{patch_name}: creates {path} which "
                                  f"already exists (created by "
                                  f"{st.created_by or 'earlier patch'})")
                elif st.seen and st.alive is None:
                    errors.append(f"{patch_name}: creates {path} which an "
                                  f"earlier patch already modified "
                                  f"(so it existed upstream)")
            elif kind in ("modify", "delete"):
                if st.alive is False:
                    errors.append(f"{patch_name}: {kind}s {path} after it "
                                  f"was deleted")
            st.touches.append((patch_name, kind))

            # --- index 해시 진단
            if sec.index_old is None:
                stats["no_index_sections"] += 1
                if st.seen:
                    stats["chain_gaps"] += 1
                st.hash_gap = True
            else:
                old_zero = set(sec.index_old) == {"0"}
                new_zero = set(sec.index_new) == {"0"}
                if kind == "create" and not old_zero:
                    errors.append(f"{patch_name}: {path} create section "
                                  f"index old hash not zero: {sec.index_old}")
                if kind == "delete" and not new_zero:
                    errors.append(f"{patch_name}: {path} delete section "
                                  f"index new hash not zero: {sec.index_new}")
                if st.last_new_hash and not st.hash_gap and not old_zero:
                    stats["chain_links_checked"] += 1
                    if not _hash_compatible(st.last_new_hash, sec.index_old):
                        stats["chain_breaks"] += 1
                        index_diag(
                            f"{patch_name}: {path} index chain break: "
                            f"previous new {st.last_new_hash} != this old "
                            f"{sec.index_old} (parallel-base generation; "
                            f"git apply ignores index without --3way)")
                elif st.seen and st.alive is not False and not old_zero \
                        and kind != "create":
                    stats["chain_gaps"] += 1
                st.hash_gap = False
                if st.fully_known() and st.alive is True and not old_zero:
                    stats["blob_hashes_checked"] += 1
                    actual = _blob_hash(st.content())
                    if not actual.startswith(sec.index_old):
                        stats["blob_hash_mismatches"] += 1
                        index_diag(
                            f"{patch_name}: {path} index old hash "
                            f"{sec.index_old} != blob hash "
                            f"{actual[:len(sec.index_old)]} of known "
                            f"content before patch (stale index line)")

            # --- 부분 적용 (컨텍스트 탐색)
            if kind == "create":
                content_lines = []
                for h in sec.hunks:
                    content_lines.extend(h.new_lines())
                    stats["added"] += h.new_count
                    stats["old_side_lines"] += h.old_count
                st.lines = list(content_lines)
                st.exact = True
                st.alive = True
                st.created_by = patch_name
                st.final_newline = not (sec.hunks
                                        and sec.hunks[-1].no_newline_new)
            else:
                if not st.seen:
                    st.alive = True  # 업스트림 존재 가정 (미검증 영역)
                delta = 0
                for h in sec.hunks:
                    stats["added"] += sum(1 for t, _ in h.lines if t == "+")
                    stats["deleted"] += sum(1 for t, _ in h.lines if t == "-")
                    stats["context"] += sum(1 for t, _ in h.lines if t == " ")
                    expected = (h.old_start if h.old_count == 0
                                else h.old_start - 1) + delta
                    old_lines = h.old_lines()
                    stats["old_side_lines"] += len(old_lines)
                    if not old_lines:
                        stats["pure_insertion_hunks"] += 1
                        pos, verified, assumed, ambiguous, found = \
                            expected, 0, 0, 0, True
                        if st.exact and not (0 <= pos <= len(st.lines)):
                            errors.append(
                                f"{patch_name}: {path} pure insertion at "
                                f"line {pos} outside known file length "
                                f"{len(st.lines)}")
                            pos = max(0, min(pos, len(st.lines)))
                    else:
                        pos, verified, assumed, ambiguous, found = \
                            _find_hunk_position(st, old_lines, expected)
                    # 약한 오프셋 증거는 인정하지 않는다: 알려진 슬롯
                    # 1~2줄만 맞는 먼 위치는 와일드카드 오탐일 수 있어,
                    # 명시 좌표에 적용하고 unresolved로 기록한다.
                    weak_offset = False
                    if found and pos != expected and not (
                            verified >= 2
                            and verified * 2 >= len(old_lines)):
                        weak_offset = True
                        stats["unresolved_context_hunks"] += 1
                        stats["offset_hunks_weak"] += 1
                        diagnostics.append(
                            f"{patch_name}: {path} hunk @@ -{h.old_start},"
                            f"{h.old_count} @@ only weak offset match "
                            f"(verified {verified}/{len(old_lines)} at "
                            f"offset {pos - expected:+d}); applied at "
                            f"stated position, context unverified")
                        pos, found = expected, False
                        verified = assumed = 0
                        for j, expect in enumerate(old_lines):
                            idx = pos + j
                            cur = (st.lines[idx]
                                   if 0 <= idx < len(st.lines) else None)
                            if cur is None:
                                assumed += 1
                            elif cur == expect:
                                verified += 1
                    stats["verified_old_lines"] += verified
                    stats["assumed_old_lines"] += assumed
                    if ambiguous:
                        stats["ambiguous_hunks"] += 1
                        diagnostics.append(
                            f"{patch_name}: {path} hunk @@ -{h.old_start},"
                            f"{h.old_count} @@ context matches "
                            f"{ambiguous + 1} positions equally; chose "
                            f"line {pos + 1} (nearest to stated)")
                    if weak_offset:
                        pass  # 위에서 진단·집계 완료
                    elif not found:
                        if st.exact:
                            errors.append(
                                f"{patch_name}: {path} hunk @@ "
                                f"-{h.old_start},{h.old_count} @@ context "
                                f"not found anywhere in known file "
                                f"content (git apply would fail)")
                        else:
                            stats["unresolved_context_hunks"] += 1
                            diagnostics.append(
                                f"{patch_name}: {path} hunk @@ "
                                f"-{h.old_start},{h.old_count} @@ context "
                                f"not found in known region; applied at "
                                f"stated position on assumption it matches "
                                f"unseen upstream (unverified)")
                    elif pos != expected:
                        stats["hunks_offset"] += 1
                        off = pos - expected
                        stats["max_abs_offset"] = max(
                            stats["max_abs_offset"], abs(off))
                        offset_hunks.append(
                            (abs(off), patch_name, path, off,
                             verified, len(old_lines)))
                    else:
                        stats["hunks_at_stated_pos"] += 1
                    old_len_before = len(st.lines)
                    while len(st.lines) < pos + len(old_lines):
                        st.lines.append(None)
                    st.lines[pos:pos + len(old_lines)] = h.new_lines()
                    if st.exact and pos + len(old_lines) == old_len_before:
                        st.final_newline = not h.no_newline_new
                    delta += h.new_count - h.old_count
                if kind == "delete":
                    if st.exact and st.lines:
                        errors.append(
                            f"{patch_name}: delete of {path} leaves "
                            f"{len(st.lines)} known lines undeleted")
                    st.lines = []
                    st.exact = True
                    st.alive = False
                    st.created_by = None
            st.seen = True

            # --- 적용 후 blob 해시
            if sec.index_new is not None:
                new_zero = set(sec.index_new) == {"0"}
                if st.fully_known() and st.alive is True and not new_zero:
                    stats["blob_hashes_checked"] += 1
                    actual = _blob_hash(st.content())
                    if not actual.startswith(sec.index_new):
                        stats["blob_hash_mismatches"] += 1
                        index_diag(
                            f"{patch_name}: {path} index new hash "
                            f"{sec.index_new} != blob hash "
                            f"{actual[:len(sec.index_new)]} of content "
                            f"after patch (stale index line; content "
                            f"itself is checked by mirror comparison)")
                st.last_new_hash = None if new_zero else sec.index_new
            else:
                st.last_new_hash = None
    stats["offset_hunks_top"] = [
        f"{p} {path} offset {off:+d} "
        f"(context verified {ver}/{total} old lines)"
        for _, p, path, off, ver, total
        in sorted(offset_hunks, reverse=True)[:5]]
    # offset_hunks_weak는 약한 증거로 기각된 오프셋 수 (위 루프에서 집계)
    return states, errors, stats, diagnostics


def check_numbering(filenames):
    """파일명 목록의 번호 연속성. 반환: (errors, numbers)"""
    errors, numbers = [], []
    for f in filenames:
        m = PATCH_NAME_RE.match(f)
        if not m:
            errors.append(f"patch filename without NNNN- prefix: {f}")
        else:
            numbers.append(int(m.group(1)))
    if numbers:
        expect = list(range(1, len(numbers) + 1))
        if sorted(numbers) != expect:
            errors.append(f"patch numbers not contiguous from 0001: "
                          f"{sorted(numbers)}")
        if numbers != sorted(numbers):
            errors.append("patch filenames do not sort in numeric order "
                          "(apply.sh applies in filename order)")
    return errors, numbers


def check_mirrors(states, root):
    """내장 사본 최종 내용 vs 현재 소스 바이트 비교."""
    results, errors = [], []
    for patch_path, src_rel in sorted(MIRRORS.items()):
        st = states.get(patch_path)
        src_path = os.path.join(root, src_rel)
        if st is None or not st.fully_known():
            errors.append(f"mirror {patch_path}: final content not fully "
                          f"known from patches (cannot byte-compare)")
            continue
        if not os.path.exists(src_path):
            errors.append(f"mirror {patch_path}: source missing: {src_rel}")
            continue
        src = open(src_path, "rb").read()
        mine = st.content()
        last_touch = st.touches[-1][0] if st.touches else "?"
        if mine == src:
            results.append((patch_path, src_rel, len(src), last_touch))
        else:
            # 첫 차이 위치
            k = next((i for i in range(min(len(mine), len(src)))
                      if mine[i] != src[i]), min(len(mine), len(src)))
            errors.append(
                f"mirror {patch_path} != {src_rel}: patch-final "
                f"{len(mine)}B vs source {len(src)}B, first diff at byte "
                f"{k} (regenerate the embedded copy in the patch)")
    return results, errors


def candidate_mirrors(states, root):
    """강제 대상은 아니지만 basename이 유일하게 일치하는 사본 후보 보고.

    패치 최종 내용이 전부 알려졌고 editor/ 아래 같은 basename 파일이
    정확히 하나 있는 경우만 비교한다. 불일치가 곧 결함은 아니다
    (호스트 적응본일 수 있음) — INFO로만 보고해 승격 판단을 돕는다.
    """
    by_base = {}
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        if rel.startswith(os.path.join("host", "patches")) \
                or "__pycache__" in rel.split(os.sep):
            dirnames[:] = []
            continue
        for fn in filenames:
            by_base.setdefault(fn, []).append(os.path.join(rel, fn))
    out = []
    for path, st in sorted(states.items()):
        if path in MIRRORS or not st.fully_known() or st.alive is not True:
            continue
        cands = by_base.get(os.path.basename(path), [])
        if len(cands) != 1:
            continue
        src = open(os.path.join(root, cands[0]), "rb").read()
        out.append((path, cands[0], st.content() == src, len(src)))
    return out


# ------------------------------------------------------------ 음성 대조군
def _synthetic_cases():
    """(이름, [(파일명, 바이트)], 기대 오류 부분문자열 or None=통과)"""
    # blob 해시 실측: "hello\nworld\n"=94954ab, "hello\nthere\n"=c4c0417
    create = (b"diff --git a/x.txt b/x.txt\nnew file mode 100644\n"
              b"index 0000000..94954ab\n--- /dev/null\n+++ b/x.txt\n"
              b"@@ -0,0 +1,2 @@\n+hello\n+world\n")
    modify_ok = (b"diff --git a/x.txt b/x.txt\nindex 94954ab..c4c0417\n"
                 b"--- a/x.txt\n+++ b/x.txt\n@@ -1,2 +1,2 @@\n hello\n"
                 b"-world\n+there\n")
    modify_bad_ctx = modify_ok.replace(b" hello", b" HELLO")
    bad_count = create.replace(b"+1,2", b"+1,3")
    chain_break = modify_ok.replace(b"index 94954ab", b"index 1234567")
    # 명시 좌표가 틀렸지만 컨텍스트가 오프셋 위치에 있는 경우 (git apply 흡수)
    modify_offset = modify_ok.replace(b"@@ -1,2 +1,2 @@", b"@@ -5,2 +5,2 @@")
    dup_section = create + create
    traversal = create.replace(b"x.txt", b"../x.txt")
    recreate = create + create.replace(b"x.txt", b"y.txt") + \
        create  # x 재생성 (중복 섹션은 패치 간이라 허용, 생명주기 위반)
    upstream_then_match = (
        b"diff --git a/u.txt b/u.txt\nindex aaaaaaa..bbbbbbb\n"
        b"--- a/u.txt\n+++ b/u.txt\n@@ -10,3 +10,4 @@\n ctx1\n+added\n"
        b" ctx2\n ctx3\n")
    upstream_second_ok = (
        b"diff --git a/u.txt b/u.txt\nindex bbbbbbb..ccccccc\n"
        b"--- a/u.txt\n+++ b/u.txt\n@@ -10,4 +10,4 @@\n ctx1\n-added\n"
        b"+changed\n ctx2\n ctx3\n")
    upstream_second_bad = upstream_second_ok.replace(b"-added", b"-other")
    return [
        ("positive-create-modify",
         [("0001-a.patch", create), ("0002-b.patch", modify_ok)], None),
        ("positive-upstream-overlap",
         [("0001-a.patch", upstream_then_match),
          ("0002-b.patch", upstream_second_ok)], None),
        ("positive-offset-context",
         [("0001-a.patch", create), ("0002-b.patch", modify_offset)], None),
        ("negative-context-not-found-exact",
         [("0001-a.patch", create), ("0002-b.patch", modify_bad_ctx)],
         "context not found anywhere"),
        ("diag-upstream-overlap-mismatch",
         [("0001-a.patch", upstream_then_match),
          ("0002-b.patch", upstream_second_bad)],
         "diag:context not found in known region"),
        ("negative-hunk-count",
         [("0001-a.patch", bad_count)], "truncated"),
        ("diag-index-chain-break",
         [("0001-a.patch", create), ("0002-b.patch", chain_break)],
         "diag:index chain break"),
        ("negative-duplicate-section",
         [("0001-a.patch", dup_section)], "duplicate section"),
        ("negative-path-traversal",
         [("0001-a.patch", traversal)], "unsafe path"),
        ("negative-recreate-existing",
         [("0001-a.patch", create), ("0002-b.patch", recreate)],
         "already exists"),
    ]


def run_selftest():
    """음성/양성 대조군 실행. 반환: (errors, case_count)"""
    errors = []
    cases = _synthetic_cases()
    for name, patches, expect in cases:
        parsed, perr = [], []
        for fname, data in patches:
            secs, errs, _ = parse_patch(fname, data)
            parsed.append((fname, secs))
            perr.extend(errs)
        _, serr, _, sdiag = simulate(parsed)
        all_err = perr + serr
        if expect is None:
            if all_err:
                errors.append(f"selftest {name}: expected pass, got "
                              f"{all_err[:2]}")
        elif expect.startswith("diag:"):
            if not any(expect[5:] in e for e in sdiag):
                errors.append(f"selftest {name}: expected diagnostic "
                              f"containing {expect[5:]!r}, got "
                              f"{sdiag[:2] or 'none'}")
            if all_err:
                errors.append(f"selftest {name}: diagnostic case also "
                              f"produced errors {all_err[:2]}")
        elif not any(expect in e for e in all_err):
            errors.append(f"selftest {name}: expected error containing "
                          f"{expect!r}, got {all_err[:2] or 'no errors'}")
    # 번호 공백 대조군
    errs, _ = check_numbering(["0001-a.patch", "0003-c.patch"])
    if not errs:
        errors.append("selftest numbering-gap: expected error, got none")
    # strict-index 승격 대조군: 체인 단절이 FAIL이 돼야 한다
    parsed = []
    chain_case = next(c for c in _synthetic_cases()
                      if c[0] == "diag-index-chain-break")
    for fname, data in chain_case[1]:
        secs, _, _ = parse_patch(fname, data)
        parsed.append((fname, secs))
    _, serr, _, _ = simulate(parsed, strict_index=True)
    if not any("index chain break" in e for e in serr):
        errors.append("selftest strict-index: chain break not promoted "
                      "to error")
    return errors, len(cases) + 2


def run_checks(patch_dir, root, strict_index=False):
    """전체 체크. 반환: dict(errors={area:[...]}, stats, info=[...], ...)"""
    result = {"errors": {}, "info": [], "stats": {}}
    if not os.path.isdir(patch_dir):
        result["errors"]["numbering"] = [f"patch dir missing: {patch_dir}"]
        return result
    filenames = sorted(f for f in os.listdir(patch_dir)
                       if f.endswith(".patch"))
    num_err, numbers = check_numbering(filenames)
    if num_err:
        result["errors"]["numbering"] = num_err
    result["patch_count"] = len(filenames)
    result["numbers"] = numbers

    parsed, parse_errors, warnings = [], [], []
    for f in filenames:
        data = open(os.path.join(patch_dir, f), "rb").read()
        secs, errs, warns = parse_patch(f, data)
        parsed.append((f, secs))
        parse_errors.extend(errs)
        warnings.extend(warns)
    if parse_errors:
        result["errors"]["parse"] = parse_errors
    result["warnings"] = warnings
    if parse_errors:
        # 파싱이 깨진 시리즈의 시뮬레이션 결과는 신뢰할 수 없다.
        result["info"].append("simulation skipped: parse errors present")
        return result

    states, sim_errors, stats, diagnostics = simulate(
        parsed, strict_index=strict_index)
    if sim_errors:
        result["errors"]["partial-apply"] = sim_errors
    result["diagnostics"] = diagnostics
    result["states"] = states
    result["stats"] = stats

    mirror_ok, mirror_errors = check_mirrors(states, root)
    result["mirrors_ok"] = mirror_ok
    if mirror_errors:
        result["errors"]["mirrors"] = mirror_errors
    result["candidates"] = candidate_mirrors(states, root)

    multi = {p: len(st.touches) for p, st in states.items()
             if len(st.touches) > 1}
    result["unique_paths"] = len(states)
    result["multi_touch"] = multi
    result["fully_known_final"] = sum(
        1 for st in states.values() if st.fully_known() and st.alive)
    result["partial_final"] = sum(
        1 for st in states.values()
        if st.alive and not st.fully_known())
    result["unknown_slots"] = sum(
        sum(1 for l in st.lines if l is None) for st in states.values())
    result["deleted_final"] = sum(
        1 for st in states.values() if st.alive is False)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--patches-dir", default=DEFAULT_PATCH_DIR)
    ap.add_argument("--root", default=ROOT, help="editor/ 루트 (사본 대조용)")
    ap.add_argument("--json", action="store_true", help="요약을 JSON으로")
    ap.add_argument("--strict-index", action="store_true",
                    help="index 체인 단절/blob 불일치를 FAIL로 승격")
    args = ap.parse_args(argv)

    self_errors, self_cases = run_selftest()
    r = run_checks(args.patches_dir, args.root,
                   strict_index=args.strict_index)
    stats = r.get("stats", {})
    failures = 0

    def emit(area, pass_msg):
        nonlocal failures
        errs = r["errors"].get(area, [])
        if errs:
            failures += len(errs)
            for e in errs[:50]:
                print(f"FAIL patch-series-{area}: {e}")
            if len(errs) > 50:
                print(f"FAIL patch-series-{area}: ... and "
                      f"{len(errs) - 50} more")
        else:
            print(f"PASS patch-series-{area}: {pass_msg}")

    if self_errors:
        failures += len(self_errors)
        for e in self_errors:
            print(f"FAIL patch-series-selftest: {e}")
    else:
        print(f"PASS patch-series-selftest: {self_cases} synthetic "
              f"positive/negative controls behave as expected")

    nums = r.get("numbers", [])
    emit("numbering",
         f"{r.get('patch_count', 0)} patches "
         f"{nums[0]:04d}-{nums[-1]:04d} contiguous" if nums else "no patches")
    emit("parse",
         f"{stats.get('sections', 0)} sections "
         f"({stats.get('plain_sections', 0)} plain), "
         f"{stats.get('hunks', 0)} hunks, strict counts/coords/paths")
    old_total = stats.get("old_side_lines", 0)
    verified = stats.get("verified_old_lines", 0)
    assumed = stats.get("assumed_old_lines", 0)
    emit("partial-apply",
         f"creates {stats.get('creates', 0)}/modifies "
         f"{stats.get('modifies', 0)}/deletes {stats.get('deletes', 0)}; "
         f"hunks at stated pos {stats.get('hunks_at_stated_pos', 0)}, "
         f"offset-applied {stats.get('hunks_offset', 0)} "
         f"(max |offset| {stats.get('max_abs_offset', 0)}), "
         f"ambiguous {stats.get('ambiguous_hunks', 0)}, "
         f"unresolved-context {stats.get('unresolved_context_hunks', 0)}; "
         f"old-side lines {old_total}: {verified} verified against known "
         f"content, {assumed} assumed from unseen upstream")
    print(f"INFO index diagnostics: chain links checked "
          f"{stats.get('chain_links_checked', 0)}, breaks "
          f"{stats.get('chain_breaks', 0)}; blob hashes checked "
          f"{stats.get('blob_hashes_checked', 0)}, mismatches "
          f"{stats.get('blob_hash_mismatches', 0)}; sections without "
          f"index {stats.get('no_index_sections', 0)}, unverifiable "
          f"chain gaps {stats.get('chain_gaps', 0)} "
          f"(--strict-index promotes breaks/mismatches to FAIL)")
    for d in r.get("diagnostics", [])[:30]:
        print(f"INFO diagnostic: {d}")
    if len(r.get("diagnostics", [])) > 30:
        print(f"INFO diagnostics total: {len(r['diagnostics'])} "
              f"(first 30 shown; --json for all)")
    for t in stats.get("offset_hunks_top", []):
        print(f"INFO largest-offset hunk: {t}")
    mirrors_ok = r.get("mirrors_ok", [])
    emit("mirrors",
         f"{len(mirrors_ok)}/{len(MIRRORS)} embedded copies byte-identical "
         f"to source (" + ", ".join(
             f"{os.path.basename(p)} {size}B last={last}"
             for p, _, size, last in mirrors_ok) + ")")

    for w in r.get("warnings", [])[:20]:
        print(f"INFO warning: {w}")
    if r.get("warnings"):
        print(f"INFO warnings total: {len(r['warnings'])}")
    multi = r.get("multi_touch", {})
    if multi:
        top = sorted(multi.items(), key=lambda kv: -kv[1])[:5]
        print(f"INFO paths: {r.get('unique_paths', 0)} unique, "
              f"{len(multi)} multi-touch, top: "
              + ", ".join(f"{p} x{c}" for p, c in top))
        print(f"INFO final state: {r.get('fully_known_final', 0)} files "
              f"fully known, {r.get('partial_final', 0)} partial "
              f"({r.get('unknown_slots', 0)} unknown upstream slots in "
              f"touched ranges), {r.get('deleted_final', 0)} deleted")
    for path, cand, same, size in r.get("candidates", []):
        print(f"INFO candidate-mirror {'MATCH' if same else 'DIFF'}: "
              f"{path} vs {cand} ({size}B)"
              + ("" if same else " — not enforced, may be host-adapted"))
    print("INFO limit: first-touch upstream context, upstream file "
          "existence/lengths outside hunks, Kotlin/C++ compile and device "
          "render are NOT verified here; full apply to clean v5.7.1 "
          "remains not-run")
    if args.json:
        summary = {k: v for k, v in r.items()
                   if k not in ("states", "multi_touch")}
        summary["multi_touch_count"] = len(multi)
        print(json.dumps(summary, ensure_ascii=False, indent=2,
                         default=str))
    if failures:
        print(f"patch_series_check: {failures} FAIL")
        return 1
    print("patch_series_check: all PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
