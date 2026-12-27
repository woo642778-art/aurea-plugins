# 배치 9(템플릿 재도입 10개) + 10(나머지 셰이더)

작성: 2026-12-27. 설치·푸시·디바이스 렌더 없음. STATE.md 미수정.
DustTransition 원본 미접촉. 오프라인 CanvasKit/PIL 검증이며
C++ 호스트 경로·Kotlin 컴파일 검증이 아니다.

## 배치 9: 템플릿 10개 — 복원 가능, 변환·구현 완료

### 복원 근거

- 제거 기록: `docs/useless_removal_2026-12-27/REMOVED.md` 5번
  (panel 10개, id·버전 명시). 현재 소스에는
  `claude-src/templates/`에 audio-presets·sound-effects만 남았다.
- 아카이브: 제거 후 아카이브(3094)에는 없고, 제거 전 아카이브
  `source-archive/aurea-plugins-3181-mobile-removed.tar.xz.b64.part-*`
  에 10개 전부 `plugin.json`+`main.js`로 들어 있다. 복원한
  tar.xz sha256 `00ef4940…f0ab`가 아카이브 README 기록과 일치.
- 각 패널은 MOGRT식 카탈로그 패널이다: `TPL_CATALOG` 항목
  [이름, layout, anim, motif, 팔레트 4색, sizeRatio, align] +
  필드 3개(title/subtitle/extra) + 옵션(색/타이밍/스케일 등).
  생성 로직(`tplGenerate`/`tplMotif`/`tplSignature`)은 10개가
  kind별 분기를 공유한다.

### 변환·구현

- `tools/convert_templates.py`: 복원 폴더 → `editor/templates/<pack>.json`
  10개, kind `template-pack`. 템플릿 296개
  (Broadcast 28 / Chart 28 / Logo Reveal 32 / Lower Thirds 32 /
  Map 28 / Slideshow 28 / Social Media 32 / Sports 28 / Title 32 /
  Wedding 28), 요소 총 5,652개.
- 실제 에셋 동봉: 각 템플릿에 자체 생성 도형/텍스트 레이아웃
  정의(`elements`)를 구체화했다. 정규화 중심 좌표, rect/shape
  (ellipse/star/roundedSquare)/text, 색 역할(primary/accent/bg/text
  또는 리터럴), 텍스트 필드 참조, 등장 애니메이션+delay.
  동적 부분(차트 막대=values 필드, 지도 핀=stops 필드,
  슬라이드쇼 슬롯=count 옵션)은 기본값으로 전개하고 `dynamic`
  표시를 남겼다. 벤더 에셋·원본 텍스처 없음, 패널 스크립트는
  옮기지 않았다.
- 호스트 계약: `x-template.insert`에 삽입 의미론을 고정했다
  (요소당 레이어 1개 `[TPL]` 접두, 팔레트/옵션 색 해결, 필드
  텍스트, tplDur 등장 키프레임+요소별 delay, hold/out).
  삽입 실행 자체는 패널 API 어댑터(배치 7)와 카탈로그 UI(배치 11)
  소관이라 이 배치에서는 정의+계약까지다.
- 원본 결함 1건 수정: title/wedding의 left/right 정렬 텍스트가
  컴프 중심에 놓여 프레임 밖으로 잘리던 것을 정렬 기준 앵커로
  바꿨다. 그 외 겹침(로고 모티프 바가 회사명과 겹침, 방송 Tag와
  LIVE 버그 겹침, 링 모티프 솔리드 원반)은 원본 거동이라 유지하고
  여기 기록한다.

### 검증

- `tools/template_preview.py`: 296개 전수 스키마 검사 문제 0,
  팩별 첫 템플릿 640×360 미리보기 렌더를 직접 확인했다
  (방송 스트랩+티커, 차트 막대 5개+값/라벨, 로고 마크+회사명,
  로어서드, 지도 핀 4개+경로 점, 슬라이드쇼 슬롯, 소셜 캡션/CTA,
  스포츠 스코어버그, 타이틀, 웨딩 링/룰). 애니메이션·호스트
  삽입은 not-run.

## 배치 10: 나머지 셰이더

### Halo 6 / Rays 21 / Bloom 2 렌더 (배치 1b 축소분)

160×90 기본값 검은/노을 + layer 프로브, 29/29 컴파일·렌더 통과,
NaN 0, 가장자리 알파 전부 1.0. 콘택트시트 전수 직접 확인.
수치 원본: `editor/render/halo-rays-bloom-results.json`.

- Halo 6: 노을 평균 0.441–0.464(입력 0.430)로 약한 확산.
  BCC+ Halo는 검은 화면 균일 리프트 0.020(최대=평균)이라 워시
  후보. Halovision Plus Transition은 전환 중간 상태라 어둡다
  (0.283, layer 연결 시 0.544).
- Rays 21: 과한 기본값 BCC Rays Corona(노을 0.947, 밝은 픽셀
  100%), S_DissolveRays(검은 0.507/노을 0.857), CC Light Rays
  0.676, Easy Godrays 0.711, S_Rays 0.662. 약한 쪽 Resolve
  Light Rays 0.424·Resolve Rays 0.430(입력 대비 -0.007/-0.001),
  BCC+ Rays Dissolve 0.402. Traveling Rays 0.250은 전환 상태.
  검은 화면 자체발광은 Light Rays(Ignite) 0.139, Rays(DFT)
  0.067 등 제너레이터형이 섞여 있다.
- Bloom 2: Flowers Bloom은 노을 0.217로 입력을 크게 어둡게 하고
  녹색 패턴+검은 원이 지배해 블룸으로 읽히지 않는다(결함 후보).
  NightBloom은 노을 0.687·밝은 픽셀 90%로 과하다.
- layer 프로브: 반응 큰 것은 전환형(Halovision Transition
  +0.261, Traveling Rays +0.237), 나머지는 대부분 무반응/소폭이라
  글로우와 같은 backgroundLayer 기본 꺼짐 패턴으로 보인다.

### curve/gradient LUT 변환

- 대상 24개 이펙트, curve 28개 + gradient 13개. 기존 변환기는
  항등/회색 램프 스텁 함수만 냈다(편집 불가).
- 변환기 변경: `<param>_lut` 자식 셰이더 샘플링 함수로 교체,
  기본점 LUT(256×2, 행0 값/색·행1 그라디언트 알파)를 base64
  `images`에 동봉, `x-compat.luts` 메타데이터 기록. 값 형식은
  curve `[[x,y],...]`, gradient `[[pos,"#RRGGBBAA"],...]`.
  기본점은 기존 스텁 거동과 동일(항등, 회색 램프 알파=t)이라
  기본 룩은 바뀌지 않는다. 파라미터 ID/순서/기본값/프리셋 보존.
- 호스트: 패치 0009가 LUT 자식 바인딩(clamp, 정규화 좌표),
  이미지 이름 허용, runtimeXml 전달을 구현한다. 편집 UI는 잔여.
- 검증: 23/24 렌더 통과(Plexus 타임아웃), NaN 0, SkSL 71/71.
  Curves 노을 평균 0.435(입력 0.430)로 항등 기본값 유지 확인.
  수치 원본: `editor/render/curve-gradient-lut-results.json`.

### 텍스처 로딩

- 패키지 텍스처는 전 카탈로그에서 Optical Flares dirtTex 1개뿐.
  동봉·연결은 배치 1 잔여에서 완료. 이 배치는 메타데이터
  존중을 추가했다: 변환기가 wrap/colorSpace/mipmap 기본값을
  채우고, 패치 0009가 바인딩 시 wrap(repeat/clamp/mirror)과
  mipmap 샘플링을 적용한다. dirtTex는 repeat/data라 룩 변화 없음.

### 색 공간 정합

- 계약 문서 `docs/COLOR_SPACE.md` + 호스트 패치
  `host/patches/0009-color-lut.patch` (지시 번호 0007은 병렬
  배치 11–12가 먼저 사용해 0009로 변경).
- 변환본 `x-compat.colorSpace`(linear 기본/srgb) 선언, Kotlin
  파싱·runtimeXml 전달, C++ 보관, `shared/cpp/color_lut.h`에
  sRGB↔리니어 변환·톤맵 숄더(1 이하 항등, 1.5 점근)·LUT 생성
  순수 함수 구현. 헤더는 단독 컴파일+수치 테스트 통과.
- 리니어 F16 표면 전환 자체는 engine.cpp 소관이라 패치에 넣지
  않았다(계약만 고정). 패치 적용 검증은 이 환경에서 업스트림
  클론 콘텐츠 실행이 차단돼 not-run이며, 맥락은 0001–0006
  패치 본문에서 가져왔다. CI 첫 실행에서 확인 필요.

### 기본값 약함 후보 판정

- 글로우 약함 7개를 320×180에서 재확인했다(노을 기준 0.413):
  BCC+ Glow +0.003, Uni.Chromatic Glow +0.006, Glow Pro +0.003으로
  헤일로가 거의 없고, S_GlowDist -0.077·S_GlowOrthicon -0.041은
  보케 원 패턴으로 오히려 어둡게 만든다. Premiere Alpha Glow
  -0.001은 알파 없는 장면이라 무반응이 정상일 수 있다.
  Deep Glow 2 (Rowbyte) -0.002에 가장자리 알파 0.804로, 배치 1b의
  알파 손실 결함 후보가 재현된다. 판정: 6개는 임계/강도 기본값
  상향 후보, Premiere Alpha Glow는 알파 소재로 재확인 필요.
- Rays 약함 2개(Resolve 계열)와 과함 5개, Bloom 2개는 위 판정.
  기본값 조정 자체는 플러그인 소스 결정이라 이 배치에서는
  판정만 남긴다(셰이더 미수정).

### 표본 렌더 + SkSL 재검증

- 영향 범위: 변환기 변경은 curve/gradient 24개 + 텍스처 메타
  1개 + 전 이펙트 colorSpace 메타데이터 필드 추가(셰이더 무변경).
  SkSL 재검증은 curve/gradient 24개 전수로 했다.
- 나머지 셰이더 표본: 변환본 전수에서 107개 간격 결정적 표본
  24개, 160×90 검은/노을 24/24 통과, NaN 0. 가장자리 알파 <1은
  10개(디졸브/전환/매트 계열이 대부분이라 의도적 알파 스케일과
  구분 필요). 전수 렌더는 하지 않았다.

## 검증 요약 (pass/fail/not-run)

| 항목 | 결과 |
|---|---|
| 템플릿 복원·변환 10팩 296개 | pass (스키마 0 문제, 미리보기 직접 확인) |
| 템플릿 호스트 삽입 실행 | not-run (배치 7/11 소관) |
| Halo/Rays/Bloom 29 렌더 | pass 29/29, NaN 0, 가장자리 알파 1.0 |
| curve/gradient LUT 렌더 24 | 23/24 pass, NaN 0 (Plexus는 병렬 부하에서 600초 타임아웃, 컴파일은 pass) |
| SkSL 컴파일 영향 범위 | 24개 파일 71/71 패스 pass |
| 표본 렌더 24 | 24/24 pass, NaN 0 |
| color_lut.h 단독 컴파일·수치 | pass |
| 패치 0009 적용/Kotlin·C++ 컴파일 | not-run (클론 실행 차단, CI 소관) |
| 디바이스 렌더 | not-run |

## 잔여 블로커

1. 패치 0009 적용 검증 + Kotlin/C++ 컴파일 (CI).
2. engine.cpp 리니어 F16 표면 opt-in + 입출력 변환 패스.
3. curve/gradient 편집 UI, 템플릿 삽입 실행(배치 7/11).
4. 기본값 조정 결정: 글로우 약함 7, Rays 과함 5/약함 2,
   Bloom 2, Flowers Bloom 패턴 결함 원인 확인.
5. 변환본 카탈로그 재생성 시 LUT/colorSpace 반영 (현재
   `converted/`는 변경 전 산출물).
