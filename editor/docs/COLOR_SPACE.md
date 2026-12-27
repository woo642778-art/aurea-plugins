# 색 공간 정합 계약 (배치 10)

작성: 2026-12-27. 호스트 패치 `host/patches/0009-color-lut.patch`
(작업 지시는 0007이었으나 병렬 배치 11–12가 0007/0008을 먼저
사용해 0009로 번호를 바꿨다). 설치·푸시·디바이스 렌더 없음.

## 문제

변환 셰이더는 리니어 프리멀티플라이드 전제다(원본 AUREA 계약:
color 파라미터는 linear straight alpha, `AUREA_COLOR_SRGB` 매크로가
sRGB 선언 이펙트만 구분). 호스트 표면은 sRGB 프리멀티플라이드라
같은 셰이더가 더 밝게, 가산 에너지가 더 빨리 포화해 보인다.
배치 1 잔여 HDR 재측정에서 LDR 클리핑 일부가 이 불일치였음이
확인됐다(`batches/flare-elements.md` 3절).

## 계약

1. **선언**: 변환본 `x-compat.colorSpace`는 `"linear"`(기본) 또는
   `"srgb"`(원본 매니페스트가 sRGB를 선언한 경우)다. Kotlin
   `EffectDefinition.colorSpace`가 파싱해 runtimeXml `colorSpace`
   속성으로 전달하고, C++ `Definition::colorSpace`가 보관한다.
2. **리니어 표면 opt-in**: `linear` 이펙트를 포함하는 체인은
   RGBA_F16 리니어 표면에서 렌더한다. 입력은 sRGB→리니어 변환
   후 프리멀티플라이드, 패스 버퍼는 전부 F16(중간 클리핑 없음),
   체인 출력에서 톤맵 숄더 → 리니어→sRGB 인코딩 → 프리멀티플라이드
   순으로 되돌린다. `srgb` 이펙트만 있는 체인은 기존 경로 그대로다.
   표면 전환 자체는 engine.cpp 소관이라 이 패치에 넣지 않았다
   (아래 잔여 참조). 변환 함수와 숄더는 `shared/cpp/color_lut.h`에
   순수 함수로 구현돼 있어 표면 전환 시 그대로 쓴다.
3. **톤맵 숄더**: 채널별 확장 Reinhard, 흰점 4.0.
   `y = x(1+x/16)/(1+x)` — x=1에서 0.531이 아니라, 숄더는 1.0
   이하를 건드리지 않는 형태를 쓴다: x≤1이면 y=x,
   x>1이면 y = 1 + (1-exp(-(x-1)/1.5))·0.5 로 1.5에 점근한다.
   이후 sRGB 인코딩에서 1.0으로 클램프되므로 하이라이트 롤오프만
   남는다. S_DissolveGlintRainbow처럼 픽셀 58.7%가 >1인 이펙트는
   숄더만으로 부족하고 기본값 조정 대상이라는 기존 판정은 유지한다.
4. **curve/gradient LUT**: 파라미터 값 형식은 curve
   `[[x,y],...]`, gradient `[[pos,"#RRGGBBAA"],...]` JSON 문자열이다.
   호스트는 256×2 LUT(행0 값/색, 행1 그라디언트 알파)를 만들어
   `<param>_lut` 자식으로 바인딩한다(clamp-to-edge, 정규화 좌표).
   변환기는 기본점(항등/회색 램프, 알파=t)의 LUT를 `images`에
   동봉하므로 편집 전에도 바인딩된다. 편집 시 Kotlin이 같은 형식의
   PNG를 재생성해 `<image>`를 교체한다. LUT 값은 데이터로 취급해
   색 변환하지 않는다.
5. **패키지 텍스처**: `x-compat.textures.<name>`의
   `wrap`(repeat/clamp/mirror), `colorSpace`(data/srgb),
   `mipmap`(bool)를 호스트가 존중한다. `data`는 변환 없이,
   `srgb`는 리니어 표면에서 디코딩해 바인딩한다. runtimeXml에는
   `name:wrap:colorSpace:mipmap` 목록으로 전달한다.

## 검증 상태

- 오프라인: LUT 동봉 변환본 24개(curve 28/gradient 13) 렌더로
  항등 기본값이 기존 스텁과 같은지 확인 (`batches/templates-remaining.md`).
- 패치는 업스트림 클론에 적용 검증하지 못했다. 이 환경에서 클론
  콘텐츠 실행(패치 적용 포함)이 실행 위험 검사로 차단됐고, 맥락은
  0001–0006 패치 본문에서 가져왔다. CI 첫 실행에서 확인해야 한다.
- Kotlin/C++ 컴파일, F16 표면 전환, 디바이스 렌더는 not-run.

## 잔여

1. engine.cpp 리니어 F16 표면 opt-in + 입출력 변환 패스 삽입.
2. curve/gradient 편집 UI (점 편집기) — 값 형식과 LUT 재생성 경로는
   이 계약으로 고정, UI는 패널/설정 배치 소관.
3. 텍스처 밉맵 생성(현재 샘플링 옵션만 존중, 밉 체인은 Skia 기본).
