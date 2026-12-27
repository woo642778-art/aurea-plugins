# 전수 변환기 단계: AUREA 카탈로그 3,094개 → AbsentMotion 형식

작성: 2026-12-27. 설계: `~/workspace/absentmotion-editor/docs/DESIGN.md`
마일스톤 2. 대표 5개 프로토타입은 `docs/CONVERSION.md` 참조.
베이스: AbsentMotion v5.7.1 태그 (Apache-2.0, NOTICE 보존, 상표 미사용).

## 결과 요약

카탈로그 3,094개 (shader 2,518 / shader3d 15 / panel 446 / audio 115).

| 구분 | 수 | 비고 |
|---|---|---|
| 변환 완료 | 2,533 | shader 2,518 + shader3d 15 전부 |
| 변환 대상 아님 | 561 | panel 446 (패널 API 어댑터 필요), audio 115 (오디오 DSP 그래프 필요) |
| 변환 실패 | 0 | 파라미터/프리셋 보존 검증 위반 0 |

실제 SkSL 컴파일 검증 (CanvasKit WASM 0.42.0, `RuntimeEffect.Make` —
실제 Skia SkSL 컴파일러이며 심이 아니다. 단, 디바이스 렌더 검증은 아니다):

| 구분 | 수 | 비율 |
|---|---|---|
| 패스 컴파일 성공 | 3,707 / 3,707 | 100% |
| 이펙트 파일 성공 | 2,533 / 2,533 | 100% |
| 대표 5개 | 12 / 12 패스 | 100% |

파라미터 277,614개, 프리셋 36,926개의 id/순서/기본값/프리셋 값이
원본 매니페스트와 일치함을 변환기가 이펙트마다 검증한다(위반 시 실패 처리).

렌더 회귀 (원본 vs 변환본, 검은 화면+노을, 기본값, 320×180, 표본 60개
고정 시드): 60/60 렌더 성공, 120개 장면 전부 평균 절대 차이 3e-8 이하,
최대 차이 1e-6 수준, NaN 0. 변환본은 SkSL 실행 환경이 없어 GLSL 심으로
되돌려 렌더했으므로 로직/배선 보존 검증이며 Skia 렌더 검증이 아니다.
전수 렌더는 표본 속도 기준 약 10분으로 추정되나 이번 단계에서는
표본 60개로 했다.

## SkSL 컴파일 실패 5개 → 변환기 수정으로 해소 (2026-12-27)

콤마 선언 목록 파싱, int 식 판정 강화(캐스트/삼항 분기), 중첩 동명 호출
innermost-first 변환, 비상수 하강 루프 변환, 헬퍼 전방 선언 자동 삽입으로
일반화해 수정했다. 재변환 후 5/5 파일·15/15 패스 통과, 전수 체크
3,707/3,707 패스·2,533/2,533 파일 (100%). 원래 실패 원인은 아래 표.

| 이펙트 | 원인 |
|---|---|
| community.c6fx.flowers-bloom | 동명 변수의 스코프 타입 모호성으로 int 헬퍼가 float 인자를 받음 |
| community.c6fx.mazefx | `max(int식, 1.0)` — int 식 판정 불가 (삼항+파라미터 혼합) |
| community.gxfx.tao | 하강 루프 `for (int q_j = q_n2 - 1; q_j >= 1; --q_j)` 미변환 |
| community.rowbyte.3d-composite | 사용보다 뒤에 정의된 헬퍼 `dc_signed` (SkSL은 선언 후 사용) |
| community.superluminal.superluminal-stardust | `max(q_count, 1)` — 동명 변수 스코프 타입 모호성 |

## 변환기가 처리하는 SkSL 제약 (실측으로 확인)

SkSL에는 전처리기, 비트 연산자, `%`, `uint`, 암묵적 int→float 변환,
배열 생성자/초기화, 동적 인덱싱(루프 변수 제외), `shader` 함수 파라미터,
`bool` uniform, 도함수(dFdx/fwidth), `while`, `discard`, 재귀가 없다.
변환기는 이를 각각 처리한다:

- 전처리기: 조건부/객체·함수 매크로(줄 단위, 줄 연속 포함)를 평가·확장.
  호스트 define: AUREA_PLUGIN, AUREA_PASS_INDEX/COUNT, AUREA_COLOR_SRGB,
  AUREA_HISTORY/AUDIO(매니페스트 uses), AUREA_DEPTH_VALID(sceneDepth),
  AUREA_COMPUTE_VALID=0.
- 비트 연산: 16비트 반쪽 연산 기반 산술 헬퍼(2의 보수 비트 패턴 보존).
  연쇄 연산(a ^ b ^ c) 포함. 단, 피연산자는 primary 식 단위라
  `a + b >> c` 같은 우선순위 혼합은 근사될 수 있다.
- sampler 함수 파라미터: 구체 샘플러별 클론으로 특수화(중첩 포함).
- 동적 인덱싱: 균형 이진 select 트리 / if 트리로 재작성 (배열 1,024까지,
  글리프 표 518 포함). 387개 이펙트에 적용.
- 루프: 비상수 초기화/경계는 상수 범위 + continue/break 가드.
  초기화 하한 -4096, 경계 상한 8192 캡이 있다.
- int max/min/clamp/abs/sign: 스코프 근사 타입 판정(최근 선언 우선)으로
  int 헬퍼로 교체. 위 실패 3건이 이 판정의 한계다.
- 도함수: dFdx/dFdy→0, fwidth→0.001 근사 (22개 이펙트). 호스트가
  도함수를 제공하면 제거할 근사다.
- textureSize: 알려진 샘플러는 `<name>_size` uniform, 모르는 경우
  패스 크기 근사 (13개 이펙트).
- 예약어/호스트 uniform과 충돌하는 파라미터 id는 uniform 이름만
  `p_<id>`로 바꾸고 원래 id는 JSON에 보존한다.

## 스텁으로 남은 것 (호스트 확장 필요, 다음 마일스톤 입력)

변환은 되지만 의미가 스텁인 항목. `x-compat.issues`에 이펙트별로 기록된다.

1. **패스 그래프 실행기**: 순정 AbsentMotion JSON은 단일 sksl만 지원.
   `passes` 확장 배열(target/scale/inputs/sksl)을 실행하는 호스트 필요.
   패스 분포: 1패스 1,960 / 2패스 233 / 3패스 279 / 4+패스 61 (최대 32).
2. **layerImage**: 파라미터 3,442개. 레이어 선택 UI, 텍스처 바인딩,
   `<id>_connected` float uniform, `<id>_size` uniform 필요.
   curve 28개/gradient 13개는 LUT 또는 함수 생성 필요 (현재 항등/회색 램프 스텁).
3. **히스토리**: aurea_history 사용 이펙트에 프레임 캐시 frame(-1) 필요.
   현재 소스 장면으로 바인딩되는 스텁.
4. **오디오 스펙트럼**: 12개 이펙트 스텁 (aurea_audio=0). 스펙트럼 uniform 필요.
5. **3D/라이트 레이어**: shader3d 15개 전부 2D 경로 스텁.
   aurea_layer_valid/position/axis, 카메라, 깊이 입력 필요.
   sceneDepth 2개 이펙트도 깊이 0.5 스텁.
6. **컴퓨트**: Newton 1개 (버퍼 24패스 상당). SkSL에 스토리지 버퍼가
   없어 Metal compute 패스 또는 fragment 근사 필요. 현재 fragment 폴백.
7. **panel 446개**: 패널 API 어댑터 (파일/렌더 큐/인코더 접근 포함).
8. **audio 115개**: 오디오 DSP 그래프.
9. **좌표/단위/색**: angle deg→rad 호스트 변환, point 레이어 상대 0..1 →
   패스 uv 변환(마진 포함), 샘플러 투명 보더(CLAMP_TO_BORDER),
   리니어 프리멀티플라이드 색 공간 확인. 어긋나면 테두리 결함이 재발한다.
10. **텍스처 에셋**: Optical Flares dirt.png 등 패키지 텍스처 바인딩.
11. **도함수**: 위 근사 22개 이펙트. Skia 런타임 이펙트에서 도함수
    사용 가능 여부를 호스트에서 확인해야 한다.

## 산출물과 저장소 정책

- `converted/` (2,533개 JSON + index.json + failures.json, 약 213MB)는
  변환기로 언제든 재생성 가능한 산출물이라 저장소에 올리지 않는다
  (`.gitignore`). 소스 카탈로그와 중복되는 대용량 생성물을 커밋하면
  이후 모든 변경이 비대해진다.
- 저장소에는 변환기/검증 도구, 대표 5개 변환본, 문서, 검증 리포트
  (JSON 수치)를 올린다. PNG 비교 이미지는 바이너리라 제외한다.
- 재현: `python3 tools/convert.py --catalog converted` (약 3.5분),
  `node tools/sksl_check.mjs converted` (CanvasKit 필요, 약 30초),
  `python3 tools/render_regression.py --count 60`.

## 한계 명시

- CanvasKit WASM 컴파일은 실제 SkSL 컴파일이지만 iPad/Skia 디바이스
  렌더가 아니다. 타일 모드, 색 공간, 성능은 호스트 통합 후 검증해야 한다.
- 렌더 회귀는 GLSL 심 경유라 Skia 렌더 동일성을 보장하지 않는다.
- IPA 생성, 앱 설치, Drive 동기화는 이번 단계에서 하지 않았다.
- DustTransition은 변환 대상에 포함됐고 원본 소스는 건드리지 않았다.
