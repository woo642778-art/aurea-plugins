# 대표 5개 프로토타입: AUREA → AbsentMotion 형식 변환

작성: 2026-12-27. 설계: `~/workspace/absentmotion-editor/docs/DESIGN.md` 마일스톤 1.
베이스: AbsentMotion v5.7.1 태그 (Apache-2.0, NOTICE 보존, 상표 미사용).
이 디렉터리는 aurea-plugins 저장소의 별도 작업 영역이며, 기존 오리지널
구현(`VineEditor/`, `Plugins/`)과 충돌하지 않는다.

## 선정 5개와 이유 (DESIGN.md 마일스톤 1 지정)

| 이펙트 | 종류 | 파라미터 | 패스 | 선정 이유 |
|---|---|---|---|---|
| Optical Flares | shader3d | 157 | 2 | 플레어 대표, 텍스처(dirt.png)·라이트 레이어·point/color/enum 포함 |
| BCC+ Multi-Star | shader | 83 | 3 | 하이라이트 추출+스포크 멀티패스 |
| StreakMachine | shader | 99 | 2 | 아나모픽 스트릭, point 2개 |
| S_LensFlare | shader | 141 | 2 | Sapphire 계열 플레어, layerImage 3개 |
| S_Glow | shader | 131 | 3 | 글로우 대표, 프리셋 32개, layerImage 5개 |

## 변환 규칙 (tools/convert.py)

매니페스트:
- float/int/angle → `float` (angle은 unit "deg"), bool → `switch`,
  enum → `choice`(+options), color → `color`, point → `point`.
  기본값·범위·step·순서 보존. `visible_if` → `when` (bool은 1/0).
- layerImage/layer는 AbsentMotion 파라미터 종류에 없어 `x-compat.layerInputs`에
  기록하고, 셰이더에는 `uniform shader <id>` + `uniform bool <id>_connected`
  (layer는 `uniform float <id>`)로 선언한다.
- 프리셋은 id/name/values 그대로 보존.
- AbsentMotion 순정 이펙트 JSON은 단일 `sksl` + 호스트 입력
  (image/blurred/backdrop)만 지원하므로, 멀티패스는 `passes` 확장 배열
  (target/scale/inputs/sksl)로 유지한다. **호스트 런타임 확장이 필요하다.**

셰이더 (GLSL 4.50 → SkSL):
- 타입: vec2/3/4→float2/3/4, ivec→int, bvec→bool, mat→floatNxN,
  sampler2D→shader (함수 파라미터 포함).
- 샘플링: `textureLod(s, uv, lod)` → `s.eval(uv * size)`
  (SkSL eval은 픽셀 좌표). 중첩 괄호 uv 식은 괄호 균형 파서로 처리.
- 엔진 심볼: aurea.region/resolution/layer → u_region/u_resolution/u_layer
  uniform, aurea.time.x/y/z → time/u_frame/u_fps, aurea_source → image.
- 헬퍼(aurea_luma/hash/noise/fbm/srgb 변환/premultiply 등)는 문서화된
  AUREA 의미론 그대로 SkSL 프리루드로 제공. 근사식(pow 2.2)이 아니라
  조각별 sRGB 식을 써야 픽셀 차이가 사라진다(실측).
- 진입점: `half4 main(float2 xy)`가 `aurea_main(xy/size)`를 호출.
- 파라미터 uniform: float 계열은 `uniform float`, point는 `uniform float2`
  (레이어 상대 0..1), color는 `layout(color) uniform half4`, angle은
  **라디안**으로 들어온다고 가정(호스트가 deg→rad 변환 필요).

## 렌더 비교 (tools/render_compare.py)

같은 장면(검은 화면, 노을), 기본값, 480×270, 마진 0.
원본은 기존 오프라인 렌더러(moderngl/llvmpipe), 변환본은 SkSL 실행
환경이 없어(Skia 런타임 부재: skia-python이 libEGL 요구) 기계적 심으로
GLSL로 되돌려 같은 렌더러에서 실행했다. 즉 **변환이 셰이더 로직과
파라미터 배선을 보존하는지**를 검증한 것이며, Skia 컴파일·디바이스
렌더 검증이 아니다.

결과 (render/compare-results.json, 이미지 render/compare-*.png):
- 5개 전부 컴파일 OK, NaN 0, 가장자리 알파 원본·변환본 모두 1.0.
- 평균 절대 차이: Multi-Star·S_Glow(검은 화면) 0, 나머지 1e-10 수준,
  최대 차이 6e-7 이하. 사실상 픽셀 동일.

## 변환 실패 / 수동 개입 지점 (전수 변환기 설계 반영)

1. **멀티패스 호스트 부재**: 순정 AbsentMotion JSON에 passes 개념이 없다.
   패스 그래프 실행기(타깃/스케일/입력 바인딩)를 호스트에 추가해야 한다.
   카탈로그 패스 수 분포: 1패스 1,964 / 2패스 233 / 3패스 279 / 4+패스 61.
2. **레이어 입력**: layerImage 3,442개 파라미터. 레이어 선택 UI와
   텍스처 바인딩, `_connected` bool uniform이 호스트에 필요하다.
3. **3D/라이트 레이어**: aurea_layer_valid/position/world_to_comp는
   현재 스텁(항상 무효 → 2D 경로). shader3d 15개, layer 파라미터 16개.
4. **히스토리/오디오**: aurea_history 사용 205패스, aurea_audio 115개.
   프레임 캐시 frame(-1)과 오디오 스펙트럼 uniform이 필요하다.
5. **컴퓨트**: aurea_load_bodies/aux/spin 24패스. SkSL에 스토리지 버퍼가
   없어 Metal compute 패스 또는 fragment 근사가 필요하다.
6. **curve/gradient 파라미터**: 28/13개. LUT 텍스처 또는 함수 생성 필요.
7. **angle 단위**: 호스트가 deg→rad 변환을 해야 한다. 안 하면 회전류가
   전부 어긋난다.
8. **point 좌표계**: AUREA는 레이어 상대 0..1을 패스 uv로 변환해 넣는다.
   마진/리전이 생기면 호스트 변환이 필요하다(프로토타입은 마진 0).
9. **샘플러 보더**: AUREA는 소스 밖 투명(CLAMP_TO_BORDER). Skia shader
   eval의 타일 모드를 투명 보더로 맞추지 않으면 테두리 결함이 재발한다.
10. **색 공간**: 원본은 리니어 프리멀티플라이드. AbsentMotion 이펙트가
    sRGB에서 도는지 리니어인지 호스트 확인이 필요하다. 다르면 입출력
    변환 패스가 필요하다.
11. **panel 446개 / audio 115개**: 셰이더 변환 대상이 아니다. 패널 API
    어댑터와 오디오 DSP 그래프가 별도로 필요하다.
12. **SkSL 엄격성**: 이번 5개는 심 컴파일을 통과했지만, 실제 SkSL은
    암묵적 int→float 변환, 배열 초기화, 예약어 등에서 GLSL보다 엄격한
    지점이 있어 전수 변환 시 실패 목록을 계열별로 모아야 한다.

## iOS 빌드 가능성 (확인만, 빌드 안 함)

- `ios/App/AbsentMotion.xcodeproj` 존재, iOS/iPadOS 17+, SwiftUI 셸 +
  Kotlin/Native + C++ Skia 엔진(Metal). SPIKE.md 기준 시뮬레이터에서
  실제 앱이 돌고, 디바이스 unsigned IPA 빌드 절차까지 문서화돼 있다.
  서명은 사이드로딩(AltStore/SideStore) 또는 개발자 계정.
- 이 환경에는 Xcode/macOS 툴체인이 없어 여기서 빌드할 수 없다.
  첫 컴파일 검증은 GitHub Actions(macOS 러너) 경로가 필요하다.
- 라이선스: Apache-2.0, LICENSE/NOTICE 유지, 수정 파일 변경 표시,
  "AbsentMotion" 상표·로고 미사용, 자체 이름 사용.

## 다음 단계 판단

변환기(마일스톤 2)로 진행할 근거가 있다: 대표 5개가 기계 변환만으로
픽셀 동일하게 재현됐고, 실패 지점은 전부 호스트 확장(패스 그래프,
레이어 입력, 히스토리, 보더/색 공간)으로 분류된다. 단, 전수 변환 전에
SkSL 실제 컴파일 검증 경로(Skia 바이너리 또는 macOS CI)를 먼저 확보해야
심 검증의 한계를 넘을 수 있다.
