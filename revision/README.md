# RX 이펙트 플러그인 for AUREA (14종, RE:Vision Effects 대응)

RE:Vision Effects 번들의 대표 도구 14종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. RE:Vision Effects의 코드, 프리셋, UI, 문서 문장은 사용하지 않았고, 이펙트 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(각 이름의 상표권은 해당 권리자에게 있습니다). RE:Vision Effects와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/REVisionFX Bundle.zip`(14개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `RE:Vision Plug-ins <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, 일부 이펙트는 프레임 히스토리 사용). 버전 1.0.0.
- ID: `community.rxfx.<slug>`.
- 전체 크기: 개별 파일 합계 1.4 MB. 파라미터 합계 158개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 텍스처 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Time | ReelSmart Motion Blur | ReelSmart Motion Blur | `motion-blur.aureaplugin` | 9 | 14 | 0 | 120 KB |
| Time | Twixtor | Twixtor | `retime.aureaplugin` | 9 | 13 | 0 | 119 KB |
| Noise & Grain | RE:Vision DE:Noise | RE:Vision DE:Noise | `de-noise.aureaplugin` | 3 | 11 | 0 | 41 KB |
| Time | RE:Vision DE:Flicker | RE:Vision DE:Flicker | `de-flicker.aureaplugin` | 7 | 7 | 0 | 92 KB |
| Time | RE:Vision FieldsKit | RE:Vision FieldsKit | `fieldskit.aureaplugin` | 1 | 6 | 0 | 14 KB |
| Matte | RE:Vision PV Feather | RE:Vision PV Feather | `pv-feather.aureaplugin` | 17 | 9 | 0 | 222 KB |
| Utility | RE:Vision RE:Fill | RE:Vision RE:Fill | `re-fill.aureaplugin` | 20 | 9 | 0 | 261 KB |
| Distort | RE:Vision RE:Flex | RE:Vision RE:Flex | `re-flex.aureaplugin` | 1 | 18 | 0 | 14 KB |
| Distort | RE:Vision RE:Lens | RE:Vision RE:Lens | `re-lens.aureaplugin` | 1 | 12 | 0 | 15 KB |
| Utility | RE:Vision RE:Map | RE:Vision RE:Map | `re-map.aureaplugin` | 1 | 13 | 0 | 14 KB |
| Color | RE:Vision RE:Match | RE:Vision RE:Match | `re-match.aureaplugin` | 7 | 9 | 0 | 93 KB |
| Stylize | RE:Vision Shade/Shape | RE:Vision Shade/Shape | `shade-shape.aureaplugin` | 15 | 14 | 0 | 197 KB |
| Blur | RE:Vision SmoothKit | RE:Vision SmoothKit | `smoothkit.aureaplugin` | 17 | 10 | 0 | 222 KB |
| Stylize | RE:Vision Video Gogh | RE:Vision Video Gogh | `video-gogh.aureaplugin` | 4 | 13 | 0 | 54 KB |

## 구현 요약

모듈은 `tools/ccfx/rx_motion.py`(움직임/시간 5종), `rx_tools.py`(도구 9종)입니다.

- 광학 흐름: 1/4 해상도 휘도 쌍, 1/8 해상도 9x9 거친 탐색, 1/4와 1/2 해상도 5x5 세분, 엣지 인식 평활의 피라미드 블록 매칭. Max Displacement, Vector Detail, Smoothing, Edge Aware, Motion Bias, Image Prep 컨트롤로 조정합니다.
- ReelSmart Motion Blur(RSMB 대응): 현재 프레임과 이전 프레임 출력(히스토리) 사이의 흐름을 따라 최대 48샘플을 모읍니다. 외부 벡터 레이어 입력, 전경 매트, 벡터 보기를 지원합니다.
- Twixtor(Twixtor 대응): `Next Frame` layerImage에 다음 프레임 클립을 연결하고 `Frame Position`(0~1)을 움직여 두 프레임 사이를 보간합니다. 보간 4종(Nearest, Blend, Motion Weighted Blend, Motion Warp with Occlusion), 가림 처리, 모션 블러를 지원합니다.
- DE:Noise는 양방향 필터 2단과 히스토리 시간 평균, DE:Flicker는 1/8 해상도 통계와 지역 가우시안 비교입니다.
- RE:Fill은 9단계 풀-푸시 피라미드, Video Gogh는 구조 텐서 흐름을 따라 노이즈를 적분하는 붓 터치입니다.

## 원본과 다른 점

사실:
- AUREA 셰이더는 임의의 과거/미래 프레임을 읽을 수 없습니다. 그래서 RSMB와 DE:Noise는 이전 프레임 출력(히스토리)을 기준으로 하고, Twixtor는 사용자가 다음 프레임을 별도 레이어로 연결해야 합니다. 원본처럼 클립 속도를 바꾸는 시간 재매핑 자체는 AUREA의 Time Remap과 함께 써야 합니다.
- 제외: Twixtor Pro의 추적 점/가이드 스플라인, 별도 매트 레이어 기반 다층 보간, RE:Vision의 ML 기반 기능, Fluid 시리즈, ReelSmart Fluo 등.
- 흐름 해상도는 최대 1/2입니다. 원본 Best 품질보다 미세 움직임 추정이 거칩니다.

추정(검증하지 못함):
- 컨트롤 이름, 기본값, 범위는 제품 지식에 근거했습니다. 이번 작업에서 원본 문서를 직접 읽지 못했으므로 일부가 원본과 다를 수 있습니다.
- RE:Vision Bundle 25.08에 포함된 정확한 제품 목록은 확인하지 못했습니다.

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite revision
python3 tools/ccfx/preview.py --suite revision --out /tmp/rx-preview --motion 6,0,4
```
