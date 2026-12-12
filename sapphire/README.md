# SX 이펙트 플러그인 for AUREA (58종, Sapphire 대응)

Boris FX Sapphire의 대표 효과 58종을 AUREA 플러그인(Plugin V3, GLSL 셰이더)으로 독자 구현한 패키지입니다. Boris FX의 코드, 프리셋, 이미지 자산, UI는 사용하지 않았고 이름에도 상표를 쓰지 않았습니다(`SX` 접두어). 대응하는 원본 효과 이름은 아래 표의 "대응 원본" 열에 적었습니다. Boris FX와는 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/sx-all.zip`(58개 묶음, 압축을 풀어 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `SX <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin: 3`, `kind: shader`, linear 프리멀티플라이드 작업 공간.
- ID: `community.sxfx.<slug>`. 이후 버전에서도 ID와 파라미터 순서를 유지해야 기존 프로젝트 값이 보존됩니다.
- 길이 파라미터는 모두 레이어 px 단위이므로 축소 프리뷰와 최종 내보내기 결과가 같습니다.
- Render 6종: `Combine`으로 레이어를 대체(Replace)하거나 위에 합성(Over, Add, Screen, Multiply)합니다.
- Transitions 10종: `Transition Percent`(0~100)를 키프레임으로 움직이고, `Destination Layer`에 다음 클립을 연결합니다. 연결하지 않으면 B가 투명이 되어 트랜지션 아웃으로 동작합니다.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 |
| --- | --- | --- | --- | --- | --- |
| Lighting | SX Glow | S_Glow | `glow.aureaplugin` | 6 | 10 |
| Lighting | SX Glow Aura | S_GlowAura | `glow-aura.aureaplugin` | 6 | 12 |
| Lighting | SX Glow Darks | S_GlowDarks | `glow-darks.aureaplugin` | 6 | 5 |
| Lighting | SX Glow Rings | S_GlowRings | `glow-rings.aureaplugin` | 6 | 12 |
| Lighting | SX Glow Noise | S_GlowNoise | `glow-noise.aureaplugin` | 6 | 10 |
| Lighting | SX Glint | S_Glint | `glint.aureaplugin` | 3 | 10 |
| Lighting | SX Glint Rainbow | S_GlintRainbow | `glint-rainbow.aureaplugin` | 3 | 13 |
| Lighting | SX Rays | S_Rays | `rays.aureaplugin` | 4 | 9 |
| Lighting | SX Edge Rays | S_EdgeRays | `edge-rays.aureaplugin` | 4 | 10 |
| Lighting | SX Lens Flare | S_LensFlare | `lens-flare.aureaplugin` | 1 | 10 |
| Lighting | SX Zap | S_Zap | `zap.aureaplugin` | 1 | 12 |
| Lighting | SX Aurora | S_Aurora | `aurora.aureaplugin` | 1 | 11 |
| Lighting | SX Light Leak | S_LightLeak | `light-leak.aureaplugin` | 1 | 11 |
| Lighting | SX Spotlight | S_Spotlight | `spotlight.aureaplugin` | 1 | 10 |
| Stylize | SX Film Effect | S_FilmEffect | `film-effect.aureaplugin` | 1 | 10 |
| Stylize | SX Grain | S_Grain | `grain.aureaplugin` | 1 | 9 |
| Stylize | SX Digital Damage | S_DigitalDamage | `digital-damage.aureaplugin` | 1 | 9 |
| Stylize | SX Halftone | S_Halftone | `halftone.aureaplugin` | 1 | 7 |
| Stylize | SX Halftone Color | S_HalftoneColor | `halftone-color.aureaplugin` | 1 | 7 |
| Stylize | SX Kaleido | S_Kaleido | `kaleido.aureaplugin` | 1 | 7 |
| Stylize | SX Mosaic | S_Mosaic | `mosaic.aureaplugin` | 1 | 7 |
| Stylize | SX Emboss | S_Emboss | `emboss.aureaplugin` | 1 | 7 |
| Stylize | SX Sketch | S_Sketch | `sketch.aureaplugin` | 1 | 10 |
| Adjust | SX Vignette | S_Vignette | `vignette.aureaplugin` | 1 | 9 |
| Adjust | SX Tint | S_Tint | `tint.aureaplugin` | 1 | 5 |
| Stylize | SX Cartoon | S_Cartoon | `cartoon.aureaplugin` | 3 | 8 |
| Adjust | SX Bleach Bypass | S_BleachBypass | `bleach-bypass.aureaplugin` | 1 | 4 |
| Stylize | SX Chromatic Aberration | S_ChromaticAberration | `chromatic-aberration.aureaplugin` | 1 | 6 |
| Blur+Sharpen | SX Blur | S_Blur | `blur.aureaplugin` | 5 | 4 |
| Blur+Sharpen | SX Blur Directional | S_BlurDirectional | `blur-directional.aureaplugin` | 2 | 3 |
| Blur+Sharpen | SX Rack Defocus | S_RackDefocus | `rack-defocus.aureaplugin` | 1 | 11 |
| Blur+Sharpen | SX Z Blur | S_ZBlur | `z-blur.aureaplugin` | 5 | 7 |
| Blur+Sharpen | SX Sharpen | S_Sharpen | `sharpen.aureaplugin` | 3 | 4 |
| Distort | SX Shake | S_Shake | `shake.aureaplugin` | 1 | 10 |
| Distort | SX Distort | S_Distort | `distort.aureaplugin` | 1 | 7 |
| Distort | SX Distort RGB | S_DistortRGB | `distort-rgb.aureaplugin` | 1 | 9 |
| Distort | SX Warp Bubble | S_WarpBubble | `warp-bubble.aureaplugin` | 1 | 5 |
| Distort | SX Warp Fish Eye | S_WarpFishEye | `warp-fish-eye.aureaplugin` | 1 | 5 |
| Distort | SX Warp Polar | S_WarpPolar | `warp-polar.aureaplugin` | 1 | 5 |
| Distort | SX Warp Puddle | S_WarpPuddle | `warp-puddle.aureaplugin` | 1 | 8 |
| Distort | SX Warp Twist | S_WarpTwist | `warp-twist.aureaplugin` | 1 | 5 |
| Distort | SX Warp Waves | S_WarpWaves | `warp-waves.aureaplugin` | 1 | 8 |
| Render | SX Clouds | S_Clouds | `clouds.aureaplugin` | 1 | 13 |
| Render | SX Gradient | S_Gradient | `gradient.aureaplugin` | 1 | 12 |
| Render | SX Grid | S_Grid | `grid.aureaplugin` | 1 | 14 |
| Render | SX Caustics | S_Caustics | `caustics.aureaplugin` | 1 | 9 |
| Render | SX Texture Plasma | S_TexturePlasma | `texture-plasma.aureaplugin` | 1 | 8 |
| Render | SX Texture Spots | S_TextureSpots | `texture-spots.aureaplugin` | 1 | 12 |
| Transitions | SX Dissolve Glow | S_DissolveGlow | `dissolve-glow.aureaplugin` | 4 | 6 |
| Transitions | SX Dissolve Blur | S_DissolveBlur | `dissolve-blur.aureaplugin` | 5 | 4 |
| Transitions | SX Dissolve Distort | S_DissolveDistort | `dissolve-distort.aureaplugin` | 1 | 6 |
| Transitions | SX Dissolve Speckle | S_DissolveSpeckle | `dissolve-speckle.aureaplugin` | 1 | 7 |
| Transitions | SX Wipe Blobs | S_WipeBlobs | `wipe-blobs.aureaplugin` | 1 | 9 |
| Transitions | SX Wipe Bands | S_WipeBands | `wipe-bands.aureaplugin` | 1 | 9 |
| Transitions | SX Wipe Checker | S_WipeChecker | `wipe-checker.aureaplugin` | 1 | 7 |
| Transitions | SX Wipe Pixelate | S_WipePixelate | `wipe-pixelate.aureaplugin` | 1 | 5 |
| Transitions | SX Wipe Stripes | S_WipeStripes | `wipe-stripes.aureaplugin` | 1 | 8 |
| Transitions | SX Wipe Circle | S_WipeCircle | `wipe-circle.aureaplugin` | 1 | 8 |

## 품질 설계

- **Glow 계열:** 밝기 추출과 1/4 해상도 프리필터를 거친 뒤, 좁은 가우시안(1/4)과 넓은 가우시안(1/8)을 분리형 패스로 계산합니다. SX Glow는 채널별 폭(Width Red/Green/Blue)을 두 스케일의 채널별 혼합으로 구현합니다.
- **Glow Rings, Glow Noise, Glow Aura:** 같은 2단 글로우 위에 등고선 링, 프랙탈 노이즈 변조, 노이즈 워프를 더합니다.
- **Shake:** 위치·회전·줌 흔들림을 시간 함수로 계산하고, 셔터 구간을 16회 샘플링해 흔들림 경로를 따라 모션 블러를 만듭니다.
- **Z Blur:** 깊이 레이어로 두 단계 블러를 연속적으로 섞습니다. 깊이 레이어가 없으면 세로 그라디언트를 깊이로 씁니다.
- **Distort, Distort RGB:** 소스 레이어(없으면 프랙탈 노이즈) 밝기의 기울기로 굴절시킵니다.
- **Caustics:** 애니메이션 셀 경계(F2-F1) 두 층을 노이즈로 워프해 만듭니다.

## Sapphire와 다른 점

사실:
- Sapphire 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 근사 구현입니다.
- 프리셋 브라우저, Effect Builder, Flare Designer, Mocha 마스크, 빌트인 마스크 입력은 AUREA 플러그인 구조에서 구현할 수 없어 제외했습니다.
- 사용자가 "대표작 그대로"를 선택했기 때문에 일부 효과는 같은 저장소의 CX 세트와 셰이더를 공유합니다. 공유하는 효과는 Lens Flare, Zap, Light Leak, Film Effect, Grain, Halftone, Sketch, Vignette, Cartoon, Bleach Bypass, Blur, Blur Directional, Rack Defocus, Sharpen, Warp Fish Eye, Warp Polar, Dissolve Blur입니다. 파라미터 이름과 기본값은 Sapphire 쪽에 맞췄습니다.

추정(검증하지 못함):
- Sapphire 2026.52의 정확한 효과 목록과 기본값은 확인하지 못했습니다. 대응 원본 이름은 오래 유지되어 온 효과 이름을 기준으로 적었으며, 일부 이름(S_ChromaticAberration, S_BleachBypass, S_Cartoon 등)은 현재 버전에서 다르게 불릴 수 있습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 58/58 통과 |
| glslangValidator(Vulkan 1.0) 컴파일, 에뮬레이트 헤더 사용 | 58/58 통과 |
| 헤드리스 Chromium WebGL2 미리보기 렌더(`preview.jpg`, 트랜지션은 50% 지점) | 58/58 렌더, 육안 검토 후 기본값 조정 |
| AUREA 실기기 설치와 렌더 | 미검증 |

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite sapphire
python3 tools/ccfx/preview.py --suite sapphire --out $PWD/sapphire/preview.png
```

소스는 `tools/ccfx/sx_light.py`, `sx_style.py`, `sx_distort.py`, `sx_render.py`입니다.
