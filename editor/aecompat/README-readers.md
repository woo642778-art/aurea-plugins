# AE 호환 리더 (슬라이스 A: 바이너리/파일 리더)

`readers.py` — 순수 Python stdlib, 읽기 전용. 플러그인 코드를 실행하지 않고,
JSXBIN을 복호화하지 않으며, 파싱한 것 이상을 주장하지 않는다.

추출한 `matchName`은 식별·리포트 전용이다. 카탈로그 재구현 이펙트로의
매핑이나 대체 적용은 하지 않는다.

## 사용법

```python
from readers import read_any, parse_pe, parse_macho, parse_pipl, parse_rifx

report = read_any("SomeEffect.aex")        # 파일 또는 .plugin 번들 디렉토리
report = read_any("SomeEffect.plugin")     # 번들이면 Contents/ 를 탐색
```

`read_any(path)` 반환값 (JSON 직렬화 가능):

```python
{
  "path": str, "format": str, "size": int | None,
  "effects": [{"name": ..., "matchName": ..., "category": ...}, ...],
  "params":  [{"name": ..., "value_candidates": [...], "source": ...}, ...],
  "executable_native": bool,
  "executable_reason": str,
  "warnings": [str, ...],
  "details": {...},   # 포맷별 파싱 구조
}
```

- `format`: `pe-aex` / `pe` / `macho-plugin` / `macho` / `macho-bundle` /
  `ffx` / `aep` / `rifx` / `zxp` / `zip` / `jsxbin` / `jsx` / `aepx` /
  `mac-resource-fork` / `pipl` / `unknown`. 확장자보다 매직 바이트를 우선한다.
- `executable_native`는 "네이티브 머신코드를 포함한다"는 뜻일 뿐,
  이 에디터에서 실행 가능하다는 뜻이 아니다. `.aex`는 Windows + AE 호스트
  ABI, Mach-O `.plugin`은 macOS + AE 호스트 ABI가 필요하며 iOS에서 그대로
  실행할 수 없다. 사유는 `executable_reason`에 적힌다.
- 없는 경로는 `FileNotFoundError`. 그 외 손상/절단 입력은 예외 대신
  `warnings` + 부분 결과를 돌려주는 것이 원칙이다.

개별 파서: `parse_pe(bytes)`, `parse_macho(bytes)`, `parse_pipl(bytes, offset=0)`,
`find_pipls(bytes)`, `parse_resource_fork(bytes)`, `parse_rifx(bytes)`,
`read_ffx(bytes)`, `read_aep(bytes)`, `read_zxp(bytes)`,
`read_jsxbin(bytes)`, `read_jsx(bytes)`.

## 포맷별 구현 범위

### PE (.aex)
DOS 헤더(`e_lfanew`), PE 시그니처, COFF(머신/섹션 수/타임스탬프/DLL 여부),
옵셔널 헤더(PE32/PE32+, 엔트리, 이미지 베이스, 데이터 디렉토리), 섹션 테이블,
임포트(DLL/함수 이름·힌트·오디널), 익스포트(이름/오디널/RVA/포워더),
리소스 디렉토리 재귀 탐색(타입/ID/언어). 모든 리소스 리프에 PiPL 검증을
시도하고(`PiPL` 명명 타입, ID 16000 포함), 실패하면 이미지 전체를 검증
스캔으로 폴백한다. `RT_VERSION`은 VS_VERSIONINFO를 파싱해 고정 버전과
StringFileInfo 키/값(CompanyName 등)을 추출한다.

### Mach-O (.plugin 파일/번들)
fat(32/64)/thin(32/64, 양 엔디언) 슬라이스별 파싱. 로드 커맨드 목록,
`LC_SEGMENT(_64)`의 세그먼트/섹션(`__TEXT`/`__DATA` 등), `LC_SYMTAB`
심볼 테이블(이름/타입/섹션/값, external·undefined 분류, 최대 5000개 보고),
링크된 dylib, rpath, UUID, `LC_MAIN`. 번들 디렉토리는 `Contents/Info.plist`
(주요 키), `Contents/MacOS/*` Mach-O, `Contents/Resources/*.rsrc`
리소스 포크에서 PiPL을 찾는다. Mach-O 본문에 임베드된 PiPL도 검증 스캔으로 찾는다.

### PiPL
Adobe 프로퍼티 리스트: `[01 00 접두] u32 version, u32 count`, 이후
프로퍼티마다 `vendor fourcc, key fourcc, u32 id, u32 length, data`.
빅엔디언(Mac)과 리틀엔디언(Windows PiPLTool 산출물, fourcc 바이트 역전)을
모두 시도해 알려진 키가 나오는 쪽을 채택한다. `propertyLength`에 패딩이
포함된 경우와 밖에 있는 경우 모두 허용한다.
알려진 키: `kind/name/catg/vers`, 엔트리 포인트
(`wx86/8664/mi32/mi64/ma64/mach/pwpc/ppcb/m68k`),
`ePVR`(AE_PiPL_Version), `eSVR`(AE_Effect_Spec_Version), `eVER`, `eINF`,
`eGLO`/`eGL2`(Global_OutFlags 1/2), `eMNA`(AE_Effect_Match_Name),
`aeFL`, `eURL`. 텍스트 프로퍼티는 Pascal 문자열(또는 C 문자열)로 디코드하고,
버전 쌍은 `[major, minor]`, 플래그는 정수로 돌려준다. 모르는 키는 의미를
추측하지 않고 `raw_hex` 미리보기만 남긴다.
`find_pipls`는 `ADBE`/`EBDA` 벤더 fourcc를 앵커로 후보를 만들고
`parse_pipl` 전체 검증을 통과한 것만 반환한다(코드 속 우연한 `ADBE`
문자열은 히트가 되지 않는다). 단, 첫 프로퍼티 벤더가 `ADBE`가 아닌
PiPL은 스캔으로 못 찾는다 — 리소스 디렉토리/포크 경유가 1차 경로다.

### RIFX (.ffx `FaFX` / .aep `Egg!`)
빅엔디언 RIFF 청크 워커: `LIST`(리스트 타입 + 자식), 홀수 크기 패드 바이트,
래퍼 청크(`tdsn` 프로퍼티 표시 이름, `pdnm` 파라미터 이름, `fnam` 이펙트
인스턴스 이름, `vfdn`)의 `Utf8` 자식, `head` 버전(major/minor),
선언 크기 뒤 XMP 트레일러 감지. 구조 트리 전체를 `details["tree"]`로 반환.
추출(전부 후보 수준, 아래 한계 참조):
- 이펙트: `fnam` 이름 + matchName 후보(벤더 접두사 `ADBE ` 등, 또는
  `LIST:Pefl`/`pjef` 내부 문자열). 페어링은 순서 휴리스틱이며
  `matchname_pairing: "heuristic-order"`로 표시된다.
- 파라미터: `pdnm` 이름 + 같은 부모 리스트의 형제 청크에서 읽은
  빅엔디언 double/float 수치 후보.
- .aep 항목: `LIST:Item`/`Fold`/`Layr`의 이름 후보, `cdta` 존재 시
  컴프 추정(`looks_like_comp`).

### .zxp / .jsxbin / .jsx
- `.zxp`: ZIP 엔트리 목록, 서명(`META-INF/`) 존재, 네이티브/스크립트
  엔트리 분류, `CSXS/manifest.xml` 파싱(번들 ID/이름/버전, Extension,
  Host 목록, RequiredRuntime, MainPath/ScriptPath, 메뉴, UI 타입).
- `.jsxbin`: `@JSXBIN@ES@x.y@` 헤더 감지와 평문 문자열 추출만.
  **복호화/디컴파일하지 않는다** (Adobe 난독화 바이트코드).
- `.jsx`: 인코딩 감지(BOM, BOM 없는 UTF-16 NUL 패턴, UTF-8 검증,
  실패 시 cp949/cp1252 중 그럴듯한 쪽 — 추측임을 경고에 명시),
  `#target`/`#include`/함수 이름/`app.project` 사용 여부.

## 한계 (과장 금지)

- **실제 Adobe 파일로 검증하지 않았다.** 테스트 샘플은 전부
  `tests/test_readers.py`가 자체 생성한 최소 바이너리다. 실제 상용
  `.aex`/`.plugin`/`.aep`의 변형(패킹, 난독화, 비표준 리소스 배치,
  최신 AE의 청크 변경)에서는 부분 결과만 나올 수 있다.
- PiPL이 없는 플러그인(런타임 `PF_Cmd_GLOBAL_SETUP` 등록만 하는 경우)은
  이름/matchName을 얻을 수 없다. 그 경우 경고를 남긴다.
- PiPL `Kind` 값은 원문 그대로 반환한다. 검증되지 않은 kind 코드의
  의미 매핑(AEEffect/AEGP 등)은 추측하지 않는다.
- PiPL 비ASCII 문자열은 원래 시스템 코드페이지로 쓰였을 수 있어
  UTF-8이 아니면 cp1252로 디코드한다 — 틀릴 수 있다.
- Mach-O 동적 심볼 테이블(`LC_DYSYMTAB` 간접 심볼, dyld 바인딩)은
  파싱하지 않는다. 스트립된 바이너리는 심볼이 거의 없을 수 있다.
  코드 서명 검증도 하지 않는다.
- .aep/.ffx 내부 스키마는 Adobe 비공개다. 청크 트리는 정확하지만
  이펙트↔matchName 페어링, 파라미터 수치, 항목/컴프/레이어 이름은
  **후보**다. 키프레임, 익스프레션, 마스크, 텍스트 문서 등은 해석하지 않는다.
- `.aepx`(XML 프로젝트)는 인코딩/텍스트 메타데이터만 보고한다.
- 파일 전체를 메모리에 읽는다. 거대한 파일(수 GB 프로젝트)은 그만큼
  메모리를 쓴다. 청크 수(20000), 심볼 보고 수(5000) 등 상한이 있으며
  닿으면 경고와 함께 절단된다.
- `.zxp` 서명 유효성은 검증하지 않는다(존재 여부만).

## 테스트

```sh
cd editor/aecompat
python3 -m unittest tests.test_readers -v
```

자체 생성 샘플: 최소 PE32+ DLL(임포트/익스포트/PiPL·버전 리소스),
Mach-O thin/fat, 리소스 포크, .plugin 번들, PiPL 빅/리틀엔디언,
RIFX .ffx/.aep(+XMP 트레일러), .zxp, .jsxbin, .jsx(UTF-16/cp949/UTF-8),
손상 입력. 22개 테스트.
