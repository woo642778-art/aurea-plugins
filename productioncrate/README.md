# LX 플러그인 for AUREA (29종, ProductionCrate LaForge 대응)

ProductionCrate LaForge 스위트에 들어 있는 After Effects 플러그인 29종의 기능을 AUREA 플러그인(GLSL 셰이더, shader / shader3d)으로 독자 구현한 패키지입니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았습니다. 이름은 대응 관계를 바로 알 수 있도록 `LX` 접두어 뒤에 원본 이름을 붙였습니다(상표권은 해당 권리자에게 있습니다). ProductionCrate와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/lx-all.zip`(29개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins** 그룹의 `LX <카테고리>` 하위 분류(Light, Stylize, Distort, Generate, Perspective, Blur & Sharpen, Simulation, Keying, Utility)에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage, shader3d 레이어 연결, 장면 깊이). 버전 1.0.0.
- ID: `community.lxfx.<slug>`.
- 전체 크기: 개별 파일 합계 991 KB. 파라미터 합계 648개. 프리셋 합계 245개.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 종류 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Light | LX Crates Easy Glow | Crates Easy Glow | `crates-easy-glow.aureaplugin` | 23 | 19 | 12 | shader | 127 KB |
| Light | LX Crates Glow | Crates Glow | `crates-glow.aureaplugin` | 24 | 41 | 11 | shader | 134 KB |
| Light | LX Crates Lightray | Crates Lightray | `crates-lightray.aureaplugin` | 6 | 21 | 10 | shader | 35 KB |
| Light | LX Crates Light Wrap | Crates Light Wrap | `crates-light-wrap.aureaplugin` | 4 | 9 | 7 | shader | 23 KB |
| Light | LX Crates Star Flare | Crates Star Flare | `crates-star-flare.aureaplugin` | 21 | 15 | 9 | shader | 118 KB |
| Blur & Sharpen | LX Crates Ring Bokeh | Crates Ring Bokeh | `crates-ring-bokeh.aureaplugin` | 5 | 19 | 10 | shader | 31 KB |
| Light | LX Crates Height Relight | Crates Height Relight | `crates-height-relight.aureaplugin` | 5 | 40 | 9 | shader | 30 KB |
| Keying | LX Crates Unmult | Crates Unmult | `crates-unmult.aureaplugin` | 1 | 8 | 6 | shader | 7 KB |
| Stylize | LX Crates HyperGlitch | Crates HyperGlitch | `crates-hyperglitch.aureaplugin` | 2 | 22 | 10 | shader | 14 KB |
| Stylize | LX Crates Hologram | Crates Hologram | `crates-hologram.aureaplugin` | 4 | 19 | 8 | shader | 24 KB |
| Stylize | LX Crates CRT | Crates CRT | `crates-crt.aureaplugin` | 4 | 22 | 8 | shader | 24 KB |
| Stylize | LX Crates VHS Master | Crates VHS Master | `crates-vhs-master.aureaplugin` | 3 | 20 | 8 | shader | 20 KB |
| Stylize | LX Crates Halftone | Crates Halftone | `crates-halftone.aureaplugin` | 3 | 15 | 9 | shader | 18 KB |
| Stylize | LX Crates Pixelate | Crates Pixelate | `crates-pixelate.aureaplugin` | 1 | 13 | 11 | shader | 8 KB |
| Stylize | LX Crates ASCII | Crates ASCII | `crates-ascii.aureaplugin` | 3 | 16 | 8 | shader | 19 KB |
| Distort | LX Crates Chromatic Aberration | Crates Chromatic Aberration | `crates-chromatic-aberration.aureaplugin` | 1 | 11 | 8 | shader | 7 KB |
| Stylize | LX Crates Final Grain | Crates Final Grain | `crates-final-grain.aureaplugin` | 4 | 15 | 8 | shader | 24 KB |
| Utility | LX Crates Rec Overlay | Crates Rec Overlay | `crates-rec-overlay.aureaplugin` | 1 | 25 | 8 | shader | 10 KB |
| Simulation | LX Crates Rain | Crates Rain | `crates-rain.aureaplugin` | 3 | 20 | 8 | shader | 20 KB |
| Stylize | LX Crates Glass | Crates Glass | `crates-glass.aureaplugin` | 6 | 20 | 8 | shader | 35 KB |
| Distort | LX Crates Distortion | Crates Distortion | `crates-distortion.aureaplugin` | 1 | 16 | 8 | shader | 8 KB |
| Perspective | LX Crates Long Shadow | Crates Long Shadow | `crates-long-shadow.aureaplugin` | 5 | 11 | 7 | shader | 29 KB |
| Perspective | LX Crates Long Gradient | Crates Long Gradient | `crates-long-gradient.aureaplugin` | 5 | 15 | 7 | shader | 29 KB |
| Distort | LX Crates Camera Shake | Crates Camera Shake | `crates-camera-shake.aureaplugin` | 1 | 17 | 8 | shader | 7 KB |
| Blur & Sharpen | LX Crates FidelityFX Upscale | Crates FidelityFX Upscale | `crates-fidelityfx-upscale.aureaplugin` | 2 | 6 | 6 | shader | 13 KB |
| Generate | LX Crates Aurora | Crates Aurora | `crates-aurora.aureaplugin` | 7 | 50 | 8 | shader3d | 46 KB |
| Generate | LX Crates Cubic Fractal | Crates Cubic Fractal | `crates-cubic-fractal.aureaplugin` | 7 | 62 | 8 | shader3d | 47 KB |
| Generate | LX Crates Black Hole | Crates Black Hole | `crates-black-hole.aureaplugin` | 7 | 43 | 9 | shader3d | 47 KB |
| Perspective | LX Crates 3D Displace | Crates 3D Displace | `crates-3d-displace.aureaplugin` | 6 | 38 | 8 | shader3d | 37 KB |

## 구현 요약

모듈은 `tools/ccfx/lx_glow.py`(빛 8종), `lx_style.py`(스타일 10종), `lx_gen.py`(2D 생성/왜곡 7종), `lx_3d.py`(3D 4종), `lx_font.py`(Rec Overlay와 ASCII가 쓰는 5x7 점 글꼴, 직접 그림)입니다.

- **빛**
  - Easy Glow / Glow: 밝은 부분을 무릎 곡선으로 뽑은 뒤 시그마가 2배씩 커지는 10단 가우시안 피라미드를 만들고, 각 단에 역제곱에 가까운 가중치를 줘 프레임 전체로 퍼지는 빛을 만듭니다. 늘이기 방향, 색조, 채도, 코어, 깜빡임이 있습니다. Glow는 여기에 R/G/B 도달 거리, 색 램프, 안개, 렌즈 먼지(절차적 또는 레이어), 글로 전용 레이어와 마스크 레이어, 필름 숄더를 더합니다.
  - Lightray: 각도 노이즈를 넣은 광원 추출 뒤 로그 방사형 3단 패스(256배 거리 범위)로 신의 빛줄기를 만들고, 경로 길이로 세기를 보정합니다. 가림 레이어를 받습니다.
  - Light Wrap: 배경 레이어를 알파 바깥에서 흐려 가장자리 안쪽으로 감쌉니다.
  - Star Flare: 6축, 축마다 3단(간격 1, 4, 16) 줄무늬와 마지막 단의 분광 색, 코어 글로입니다.
  - Ring Bokeh: 깊이 레이어로 CoC를 만들고, 최대 256샘플 황금각 게더로 링 또는 다각형 조리개와 채널별 색 번짐을 줍니다. 초점 맵 보기가 있습니다.
  - Height Relight: 휘도 또는 깊이로 높이를 만들고 두 단계 법선을 구한 뒤, 점광원 또는 평행광 3개를 높이장 그림자 추적, 블린 반사광, 주변광으로 비춥니다. 출력 5가지입니다.
  - Unmult: 최대값/휘도/평균 키, 흑백점, 알파 곡선, 채도 복원, HDR 유지입니다.
- **스타일**
  - HyperGlitch: 블록 필드 패스 위에 망점 잉크, 줄무늬, 채널 교체, 반전, 색수차, 고전 왜곡을 섞는 만화풍 글리치입니다.
  - Hologram: 스캔라인, 깜빡임, 알파 블러 글로, 색 띠, 노이즈입니다.
  - CRT: 화면 곡률, 섀도 마스크 3종, 빔 스캔라인, 블룸, 비네트입니다.
  - VHS Master: YIQ 공간에서 테이프 흔들림, 헤드 스위칭(아래쪽 좁은 띠), 노이즈 줄(구간 해시), 대역폭 블러, 색 번짐을 차례로 줍니다.
  - Halftone, Pixelate(사각, 육각, 삼각, 점, 마름모, 팔레트, 베이어 디더), ASCII(램프 5종), Chromatic Aberration(최대 24 분광 샘플), Final Grain(필름 스톡별 입자, 크기, 채널 상관), Rec Overlay(REC/PLAY/STBY, 타임코드, 배터리, 날짜, 격자, 초점 상자)입니다.
- **2D 생성/왜곡**
  - Rain: 엇갈린 셀 안에서 물방울이 멈칫거리며 미끄러지고, 흔들리는 경로를 따라 김을 닦은 자국과 작은 구슬을 남깁니다. 물방울은 렌즈처럼 뒤 장면을 넓고 뒤집힌 상으로 보여 줍니다(가장자리로 갈수록 강함). 정지 구슬, 창문 김(블러), 하이라이트, 가장자리 어둡기, 바람 방향의 3단 깊이 빗줄기가 있습니다.
  - Glass: 흐린 알파로 베벨 높이(둥근, 깎은, 부드러운 단면)를 만들고, 두께와 굴절률로 배경 레이어(없으면 서리 낀 자기 자신)를 굴절시킵니다. 3개 굴절률 분산, 프레넬 테두리, 반사광, 안쪽 그림자, 색조입니다.
  - Distortion: 변위장을 최대 32단계 따라가는 반복 변위라 한 번에 튀지 않고 흐르듯 휩니다. 맵 레이어의 휘도 기울기, RG 벡터, 또는 3D 노이즈(기울기와 컬의 혼합으로 소용돌이 조절)를 씁니다. 채널별 양(색수차), 방향 고정, 양 마스크 레이어, 필드 보기가 있습니다.
  - Long Shadow / Long Gradient: 투사 방향으로 min-plus 거리 캐스케이드(16탭 3단, 4096 단계)를 돌려 모양까지의 정확한 거리를 구하고, 그 거리로 그림자 또는 그라디언트 돌출을 칠합니다. 길이 8000 px까지, 감쇠 곡선, 끝 부드러움, 2~3색, 레이어 채우기, 그림자만 출력이 있습니다.
  - Camera Shake: 다중 옥타브 노이즈로 위치, 회전, 줌을 흔들고, 셔터 각도 안에서 최대 32 서브프레임을 평균해 실제 모션 블러를 만듭니다. 가장자리 4가지, 자동 확대, 램프 인, 시드입니다.
  - FidelityFX Upscale: 낮은 입력 배율에서 올린 영상을 지역 엣지 방향으로 늘인 이방성 Lanczos-2로 재구성하고(2x2 범위 클램프로 링잉 억제), 대비 적응형 샤프닝으로 마무리합니다. AMD 코드는 쓰지 않고 개념만 독자 구현했습니다.
- **3D (shader3d)**
  - Aurora: 하늘 슬랩 안의 발광 커튼 최대 5장을 레이마칭합니다. 굽이침, 주름, 이동하는 세로 광선, 맥동, 날카로운 아래 가장자리와 분홍 테두리, 높이 3색 램프, 거리 안개, 지평선 감쇠, 별이 있는 하늘 생성 또는 영상 위 더하기 합성입니다.
  - Cubic Fractal: 접힌 멩거 스펀지, 만델박스, 큐브 KIFS를 거리 추정 레이마칭으로 그립니다. 접기 비틀기와 애니메이션, 궤도 트랩 3색, 키/주변광, 부드러운 그림자, AO, 반사광, 테두리광, 엣지 글로, 안개, 블룸입니다.
  - Black Hole: 모든 광선을 슈바르츠실트형 1/r^4 광자 가속으로 단계 적분해 그림자, 광자 고리, 아인슈타인 고리가 저절로 나옵니다. 부피형 강착원반(안/밖 반지름, 부풀어 오르는 두께, 밀도, 불투명도, 난류, 케플러 전단, 기울기)에 도플러 빔, 중력 적색편이, 온도 램프를 줍니다. 레이어 자체 또는 절차적 별과 성운이 렌즈처럼 휩니다.
  - 3D Displace: 레이어 휘도, 맵 레이어 휘도나 알파, 장면 깊이로 높이장을 만들어 궤도 카메라로 광선 추적합니다(선형 탐색 뒤 8회 이분 정제). 조명, 그림자, 옆벽, 격자, 깊이 안개, 높이 맵 보기가 있습니다.
  - 공통: Aurora, Cubic Fractal, Black Hole은 자체 궤도 카메라와 AUREA 컴프 카메라 중에서 고르고, 전체 / 1/2 / 1/4 해상도와 품질 4단계를 줍니다.

## 사실, 가정, 한계

- 사실: 플러그인 목록과 기능 범위는 ProductionCrate의 공개 제품 페이지와 기사(cgchannel, digitalproduction)를 기준으로 정리했습니다. Easy Glow의 역제곱 감쇠, HyperGlitch의 망점/색수차/줄무늬 구성, Height Relight의 조명 3개, Black Hole의 원반 불투명도/외곽 반지름/밀도 같은 항목은 공개 설명에 있는 기능입니다.
- 가정: 번들 이름의 "1.4.8.1"이 어떤 플러그인을 포함하는지는 공개 자료로 확인하지 못했습니다. 공개 자료로 확인한 LaForge 플러그인 29종을 모두 만들었습니다. Black Hole은 2025년 12월 공개 제품이라 1.4.8.1 이후일 수 있습니다.
- 가정: 원본의 정확한 파라미터 이름과 기본값은 공개되어 있지 않아, 기능 설명에 맞춰 이름과 범위를 직접 정했습니다.
- 한계: AE 이펙트처럼 아래 레이어를 직접 읽을 수 없어, 배경이 필요한 효과(Light Wrap, Glass, Distortion 맵)는 layerImage 연결로 받습니다.
- 한계: Black Hole의 레이어 렌즈는 효과를 건 레이어가 프레임 전체를 덮는다고 보고 투영합니다. 광선 적분은 물리 근사이며 정확한 측지선 계산은 아닙니다.
- 한계: 미리보기는 WebGL 에뮬레이션 결과이며, 기기 렌더와 세부가 다를 수 있습니다. 3D 효과는 무거우므로 휴대폰에서는 1/2 해상도를 권합니다.

## 다시 빌드

```
cd tools/ccfx
python3 build.py --suite productioncrate
python3 preview.py --suite productioncrate --out /tmp/lx --dest --depth
```
