# CC 호환 이펙트 플러그인 for AUREA (71종, v4)

After Effects에 기본 포함된 Cycore(CC) 이펙트 71종을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Cycore Systems, Boris FX, Adobe의 코드, 프리셋, 이미지 자산은 사용하지 않았고 이들과 무관합니다. 이펙트 이름과 파라미터 이름은 AE 메뉴와 같게 맞췄습니다.

v3는 파라미터를 원본 컨트롤 구성과 같게 다시 맞춘 버전입니다. 원본 매뉴얼의 컨트롤 목록(이름, 순서, 종류, 선택지)을 이펙트마다 대조해 빠진 컨트롤과 선택지를 모두 넣었고, 감독(Supervised) 컨트롤은 `visible_if`로, 원본에 3D나 라이트 연동이 있는 이펙트는 `shader3d`(장면 카메라, AE 라이트, 장면 깊이)로 구현했습니다. v2 대비 파라미터 515개에서 657개, `shader3d` 1종에서 10종, 조건부 표시 60개, 프리셋 117개입니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/CycoreFX HD.zip`(71개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `CycoreFX HD <카테고리>` 하위 분류에 나타납니다.

- 형식: `aureaPlugin` format 3.1, 버전 3.0.0, linear 프리멀티플라이드 HDR 작업 공간. `shader3d`: CC Ball Action, CC Blobbylize, CC Cylinder, CC Drizzle, CC Environment, CC Glass, CC Glue Gun, CC Mr. Mercury, CC Particle World, CC Plastic. Particle World는 `sceneDepth: half`로 장면 깊이에 가려집니다.
- ID: `community.ccfx.<slug>` (v1, v2와 같음). 파라미터 구성이 v3에서 바뀌었으므로 이전 버전으로 만든 프로젝트의 값은 일부 초기화될 수 있습니다.
- 프리셋: 이펙트마다 원본 사용 예를 참고한 독자 프리셋을 넣었습니다(원본 프리셋 파일은 쓰지 않았습니다).
- 길이 파라미터는 모두 레이어 px 단위입니다. 축소 프리뷰와 최종 내보내기 결과가 같습니다. 시간 기반 이펙트(파티클, 비, 눈 등)는 레이어 시간만으로 계산되므로 어느 프레임에서 렌더링해도 같은 결과가 나옵니다.
- 트랜지션 10종: `Completion`(0~100)을 키프레임으로 움직입니다. 사라진 영역은 투명이 되어 아래 레이어가 보입니다. Glass Wipe와 WarpoMatic은 `Layer to Reveal`, Twister는 `Backside`를 연결하면 그 레이어가 보이고, Glass Wipe와 Image Wipe의 `Gradient Layer`는 와이프 순서를 정하는 맵입니다(연결하지 않으면 자기 레이어를 씁니다).
- 전체 크기: 개별 파일 합계 1.6 MB. CC 계열은 텍스처 자산 없이 절차적으로 계산하므로 파일이 작습니다. 파일 크기는 셰이더 코드 길이와 패스 수에 비례하며 품질과는 직접 관계가 없습니다.

## 목록

| 카테고리 | 이펙트 | 파일 | 종류 | 패스 | 파라미터 | 프리셋 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Blur & Sharpen | CC Cross Blur | `cross-blur.aureaplugin` | shader | 7 | 4 | 0 | 57 KB |
| Blur & Sharpen | CC Radial Blur | `radial-blur.aureaplugin` | shader | 4 | 4 | 2 | 34 KB |
| Blur & Sharpen | CC Radial Fast Blur | `radial-fast-blur.aureaplugin` | shader | 10 | 3 | 0 | 82 KB |
| Blur & Sharpen | CC Vector Blur | `vector-blur.aureaplugin` | shader | 6 | 7 | 0 | 49 KB |
| Channel | CC Composite | `composite.aureaplugin` | shader | 1 | 4 | 0 | 9 KB |
| Color Correction | CC Color Neutralizer | `color-neutralizer.aureaplugin` | shader | 1 | 17 | 3 | 10 KB |
| Color Correction | CC Color Offset | `color-offset.aureaplugin` | shader | 1 | 4 | 1 | 9 KB |
| Color Correction | CC Kernel | `kernel.aureaplugin` | shader | 1 | 12 | 4 | 9 KB |
| Color Correction | CC Toner | `toner.aureaplugin` | shader | 1 | 7 | 2 | 9 KB |
| Distort | CC Bend It | `bend-it.aureaplugin` | shader | 1 | 5 | 0 | 9 KB |
| Distort | CC Bender | `bender.aureaplugin` | shader | 1 | 5 | 0 | 9 KB |
| Distort | CC Blobbylize | `blobbylize.aureaplugin` | shader3d | 4 | 17 | 2 | 34 KB |
| Distort | CC Flo Motion | `flo-motion.aureaplugin` | shader | 1 | 8 | 0 | 9 KB |
| Distort | CC Griddler | `griddler.aureaplugin` | shader | 1 | 5 | 0 | 9 KB |
| Distort | CC Lens | `lens.aureaplugin` | shader | 1 | 3 | 0 | 9 KB |
| Distort | CC Page Turn | `page-turn.aureaplugin` | shader | 1 | 9 | 1 | 10 KB |
| Distort | CC Power Pin | `power-pin.aureaplugin` | shader | 1 | 10 | 0 | 10 KB |
| Distort | CC Ripple Pulse | `ripple-pulse.aureaplugin` | shader | 1 | 5 | 0 | 9 KB |
| Distort | CC Slant | `slant.aureaplugin` | shader | 1 | 6 | 1 | 9 KB |
| Distort | CC Smear | `smear.aureaplugin` | shader | 1 | 4 | 0 | 9 KB |
| Distort | CC Split | `split.aureaplugin` | shader | 1 | 3 | 0 | 9 KB |
| Distort | CC Split 2 | `split-2.aureaplugin` | shader | 1 | 4 | 0 | 9 KB |
| Distort | CC Tiler | `tiler.aureaplugin` | shader | 15 | 3 | 0 | 120 KB |
| Generate | CC Glue Gun | `glue-gun.aureaplugin` | shader3d | 1 | 24 | 2 | 11 KB |
| Generate | CC Light Burst 2.5 | `light-burst.aureaplugin` | shader | 5 | 7 | 2 | 42 KB |
| Generate | CC Light Rays | `light-rays.aureaplugin` | shader | 5 | 10 | 2 | 42 KB |
| Generate | CC Light Sweep | `light-sweep.aureaplugin` | shader | 3 | 9 | 0 | 25 KB |
| Generate | CC Threads | `threads.aureaplugin` | shader | 3 | 8 | 2 | 25 KB |
| Perspective | CC Cylinder | `cylinder.aureaplugin` | shader3d | 1 | 17 | 2 | 11 KB |
| Perspective | CC Environment | `environment.aureaplugin` | shader3d | 1 | 4 | 0 | 10 KB |
| Perspective | CC Sphere | `sphere.aureaplugin` | shader | 1 | 19 | 2 | 11 KB |
| Perspective | CC Spotlight | `spotlight.aureaplugin` | shader | 1 | 9 | 2 | 10 KB |
| Simulation | CC Ball Action | `ball-action.aureaplugin` | shader3d | 1 | 8 | 2 | 11 KB |
| Simulation | CC Bubbles | `bubbles.aureaplugin` | shader | 1 | 7 | 2 | 10 KB |
| Simulation | CC Drizzle | `drizzle.aureaplugin` | shader3d | 1 | 19 | 2 | 10 KB |
| Simulation | CC Hair | `hair.aureaplugin` | shader | 4 | 19 | 2 | 34 KB |
| Simulation | CC Mr. Mercury | `mr-mercury.aureaplugin` | shader3d | 2 | 28 | 2 | 27 KB |
| Simulation | CC Particle Systems II | `particle-systems-ii.aureaplugin` | shader | 2 | 23 | 3 | 31 KB |
| Simulation | CC Particle World | `particle-world.aureaplugin` | shader3d | 2 | 66 | 3 | 36 KB |
| Simulation | CC Pixel Polly | `pixel-polly.aureaplugin` | shader | 1 | 10 | 2 | 10 KB |
| Simulation | CC Rainfall | `rainfall.aureaplugin` | shader | 1 | 19 | 2 | 11 KB |
| Simulation | CC Scatterize | `scatterize.aureaplugin` | shader | 1 | 4 | 0 | 9 KB |
| Simulation | CC Snowfall | `snowfall.aureaplugin` | shader | 1 | 26 | 2 | 11 KB |
| Simulation | CC Star Burst | `star-burst.aureaplugin` | shader | 1 | 6 | 1 | 9 KB |
| Stylize | CC Block Load | `block-load.aureaplugin` | shader | 9 | 4 | 3 | 72 KB |
| Stylize | CC Burn Film | `burn-film.aureaplugin` | shader | 1 | 3 | 2 | 9 KB |
| Stylize | CC Glass | `glass.aureaplugin` | shader3d | 4 | 18 | 3 | 34 KB |
| Stylize | CC HexTile | `hextile.aureaplugin` | shader | 1 | 6 | 3 | 10 KB |
| Stylize | CC Kaleida | `kaleida.aureaplugin` | shader | 1 | 5 | 3 | 10 KB |
| Stylize | CC Mr. Smoothie | `mr-smoothie.aureaplugin` | shader | 4 | 7 | 3 | 33 KB |
| Stylize | CC Plastic | `plastic.aureaplugin` | shader3d | 4 | 21 | 3 | 34 KB |
| Stylize | CC RepeTile | `repetile.aureaplugin` | shader | 1 | 6 | 3 | 10 KB |
| Stylize | CC Threshold | `threshold.aureaplugin` | shader | 1 | 4 | 2 | 9 KB |
| Stylize | CC Threshold RGB | `threshold-rgb.aureaplugin` | shader | 1 | 7 | 1 | 9 KB |
| Stylize | CC Vignette | `vignette.aureaplugin` | shader | 1 | 4 | 2 | 9 KB |
| Time | CC Force Motion Blur | `force-motion-blur.aureaplugin` | shader | 17 | 4 | 3 | 139 KB |
| Time | CC Time Blend | `time-blend.aureaplugin` | shader | 1 | 4 | 3 | 9 KB |
| Time | CC Time Blend FX | `time-blend-fx.aureaplugin` | shader | 1 | 5 | 3 | 9 KB |
| Time | CC Wide Time | `wide-time.aureaplugin` | shader | 17 | 3 | 2 | 139 KB |
| Transition | CC Glass Wipe | `glass-wipe.aureaplugin` | shader | 4 | 5 | 2 | 33 KB |
| Transition | CC Grid Wipe | `grid-wipe.aureaplugin` | shader | 1 | 7 | 2 | 9 KB |
| Transition | CC Image Wipe | `image-wipe.aureaplugin` | shader | 4 | 7 | 3 | 33 KB |
| Transition | CC Jaws | `jaws.aureaplugin` | shader | 1 | 6 | 2 | 9 KB |
| Transition | CC Light Wipe | `light-wipe.aureaplugin` | shader | 1 | 8 | 2 | 9 KB |
| Transition | CC Line Sweep | `line-sweep.aureaplugin` | shader | 1 | 5 | 2 | 9 KB |
| Transition | CC Radial ScaleWipe | `radial-scalewipe.aureaplugin` | shader | 1 | 3 | 1 | 9 KB |
| Transition | CC Scale Wipe | `scale-wipe.aureaplugin` | shader | 1 | 3 | 2 | 9 KB |
| Transition | CC Twister | `twister.aureaplugin` | shader | 1 | 5 | 2 | 9 KB |
| Transition | CC WarpoMatic | `warpomatic.aureaplugin` | shader | 4 | 7 | 3 | 33 KB |
| Utility | CC Overbrights | `overbrights.aureaplugin` | shader | 1 | 2 | 2 | 9 KB |
| Utility | CC Simple Wire Removal | `simple-wire-removal.aureaplugin` | shader | 1 | 7 | 2 | 10 KB |

## 품질 설계

공통 엔진은 `tools/ccfx/qlib.py`(가우시안 스택, 블러 피라미드, 방사/스트릭 체인, 바이큐빅, 노이즈)와 `tools/ccfx/cc_common.py`(범프 맵, 조명 BRDF, 커버리지 안티에일리어싱, 야코비안 기반 이방성 재샘플링)입니다.

Blur & Sharpen은 정확한 박스/가우시안 커널을 다중 패스 라인 커널(최대 2048 위치)로 쌓아 큰 반경에서도 띠가 생기지 않습니다. Radial Blur와 Radial Fast Blur는 지수 감쇠 방사 체인으로 줌과 회전 블러를 만듭니다. Color Correction은 sRGB 값 기준 AE식 연산과 OKLab 보간을 함께 씁니다. Distort 14종은 해석적 역변환(Bend It의 원호 극좌표 역변환, Power Pin의 호모그래피 역변환, Griddler의 해석적 야코비안)과 출력 픽셀 발자국에 맞춘 이방성 재샘플링을 사용하고, 잘리는 경계는 1 px 커버리지로 안티에일리어싱합니다. Smear는 움직이는 가우시안 브러시의 역방향 RK2 흐름(40단계)이라 이미지가 찢어지지 않습니다. Page Turn은 원통 말림의 앞면/뒷면, 그림자, 앰비언트 오클루전, 종이 뒷면 색을 계산합니다.

Generate의 Light Burst, Light Rays는 밝은 영역 추출 후 방사 체인, Light Sweep은 알파 가장자리 법선을 이용한 하이라이트입니다. Glue Gun은 메타볼 높이장의 해석적 기울기로 굴절(n=1.5), 프레넬 반사, 스펙큘러, 접촉 그림자를 계산합니다. Perspective의 Cylinder와 Sphere는 해석적 광선 추적(8개 서브 광선 커버리지, 앞면/뒷면, 조명)이고, Spotlight는 역제곱 감쇠와 입사각 코사인을 적용합니다.

Simulation의 Particle Systems II, Particle World, Mr. Mercury는 입자별 닫힌 형식 궤적(발사, 중력, 공기 저항, 회전, 소용돌이)과 블록 단위 컬링 패스를 사용하며 최대 2048개의 입자를 그립니다. Particle Systems II는 생성 순서대로 겹치고, Particle World는 순서 무관 가중 투명도(WBOIT)로 3D 카메라 투영을 합성하며, Mr. Mercury는 메타볼 장에 환경 반사와 조명을 적용합니다. Rainfall, Snowfall, Star Burst는 깊이 층을 나눈 셀 기반 생성이고, Ball Action은 격자 광선 순회로 구를 그리며, Pixel Polly는 조각마다 정확한 아핀 역변환을 씁니다.

Stylize의 Block Load는 박스 피라미드(1/8 이후는 2x2 오프셋 평균)로 256 px 블록까지 정확한 평균을 구하고, Glass/Plastic/Mr. Smoothie는 범프 맵 기반 굴절과 조명(Effect Light 또는 연결한 AE 라이트), HexTile/Kaleida/RepeTile은 대칭 군별 닫힌 형식 좌표 접기와 경계 안티에일리어싱, Threshold는 화면 도함수 기반 안티에일리어싱, Vignette는 cos^4 법칙입니다. Time 4종은 AUREA 프레임 히스토리(이전 결과)를 사용합니다. Force Motion Blur와 Wide Time은 이전 프레임과 현재 프레임 사이 움직임을 추정해 시간 커널을 적용합니다.

### v4 품질 개선(3.1.0)

공통 셰이딩 라이브러리 `tools/ccfx/prolib.py`를 추가했습니다. 스튜디오 HDR 환경(하늘, 지면, 소프트박스 키/필/림 라이트), 슐릭 프레넬, 박막 간섭(두께 nm 기준 RGB 위상), 3D 심플렉스 노이즈와 fBm, 도메인 워프, 컬 노이즈, 흑체 색온도, 하이라이트 숄더 압축을 제공합니다.

Bubbles는 크기 분포와 두 깊이 층, 아래로 흘러내리며 소용돌이치는 박막 두께, 프레넬 반사, 굴절(Inverse Reflection), 두 개의 하이라이트를 갖는 비누 거품으로 다시 썼습니다. Burn Film은 도메인 워프 경계, 흑체 색의 불씨 선과 구멍 쪽 번짐, 그을음 질감의 탄화 띠, 둥근 불티로 다시 썼습니다. Mr. Mercury는 금속 프레넬과 환경 반사, Star Burst는 방사 방향 늘림과 구 셰이딩, Hair는 두 번째 스펙큘러 로브와 뿌리 차폐, Rainfall은 굴절 코어와 노출, Glue Gun은 환경 반사와 가장자리 감쇠, Particle Systems II와 Particle World의 구 형태 입자는 환경 반사와 코어/헤일로를 갖습니다.

외부 기법 출처(코드 복사 없음, 알고리즘만 참고): 3D 심플렉스 노이즈는 Stefan Gustavson과 Ashima Arts의 webgl-noise(MIT)와 같은 알고리즘, 흑체 색 근사는 Tanner Helland의 공개 근사식, 박막 간섭과 슐릭 프레넬은 교과서 공식입니다. Shadertoy 코드는 대부분 CC BY-NC-SA라 가져오지 않았습니다.

## AE와 다른 점

사실:
- Cycore 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다. 파라미터 구성과 시각적 거동을 맞춘 독자 구현입니다.
- AUREA 이펙트 파라미터는 그룹 없이 평면 목록입니다. 원본의 컨트롤 그룹(Producer, Physics, Light, Shading 등)은 순서만 유지했습니다.
- `visible_if`는 bool 또는 enum 하나의 값 하나만 비교할 수 있습니다. 여러 값에서 감독되는 컨트롤(예: RepeTile Blend Borders, Light Wipe Direction, Simple Wire Removal Mirror Blend, Overbrights Clip Color)은 항상 보이며 해당 모드에서는 셰이더가 값을 쓰지 않습니다.
- AUREA 플러그인은 이전 프레임의 결과(`history`)만 읽을 수 있고 다른 시간의 원본 프레임은 읽을 수 없습니다. 그래서 Force Motion Blur, Wide Time, Time Blend, Time Blend FX는 이전 결과와 움직임 추정으로 근사합니다.
- Force Motion Blur와 Wide Time의 `Native Motion Blur`, 파티클의 `Inherit Velocity %`는 AUREA 플러그인이 접근할 수 없는 정보라 값이 결과에 영향을 주지 않습니다. `Override Native Shutter`를 끄면 셔터 180도로 계산합니다.
- Time Blend FX의 Copy/Paste는 인스턴스끼리 버퍼를 공유할 수 없어 Paste 단독(Time Blend와 같은 동작)만 의미가 있습니다. `Clear` 버튼은 켜져 있는 동안 버퍼를 비우는 체크박스입니다(한 프레임만 켜지도록 키프레임).
- Simple Wire Removal의 Frame Offset은 이 레이어의 직전 렌더 프레임만 쓸 수 있어 값과 관계없이 직전 프레임을 씁니다. 와이어가 움직일 때 가장 잘 동작합니다.
- Glass, Plastic, Drizzle, Mr. Mercury 등의 `Using: AE Lights`는 연결한 라이트 레이어 1개를 흰색, 강도 100%의 점광원으로 씁니다.
- 파티클 3종은 최대 2048개 입자로 제한됩니다. 입자는 현재 Birth Rate로 생성 시점을 계산하므로 Birth Rate를 키프레임으로 맥동시키는 효과는 재현되지 않습니다. Jet 계열 애니메이션은 Direction 방향의 좁은 원뿔로 대체했습니다.
- layerImage 입력(맵 레이어, 그라데이션 레이어, 뒷면 레이어 등)은 컴포지션 크기로 들어온다고 가정합니다. 레이어가 컴포지션과 정렬되어 있을 때 정확합니다.

추정(검증하지 못함):
- 원본 기본값을 문서에서 확인할 수 없는 컨트롤은 v2 값이나 일반적인 사용 감각으로 정했습니다. 예: Block Load Completion 50, Scans 5, Kaleida Mirroring Flower와 Size 40, RepeTile Expand 200과 Tiling Unfold, Mr. Smoothie Sample A/B 위치와 Color Loop ABA, Overbrights Channels RGB Clip, Rainfall/Snowfall Embed Depth 100, Force Motion Blur 샘플 8.
- 원본이 설명만 제공하는 모드의 정확한 형태는 해석해서 구현했습니다. 예: Kaleida의 Fish Head, Can Meas, Flip Flop, Dia Cross, Flipper 대칭군, HexTile의 Fold Aligned와 Fold Seamlessly, RepeTile의 Twist와 Slide, WarpoMatic의 Contrast Differences와 Local Differences.
- Scale Wipe의 컨트롤 이름은 매뉴얼에 따라 `Scale`로 했습니다. AE 버전에 따라 `Stretch`로 표시될 수 있습니다.
- 원본과 비교한 처리 속도는 측정하지 않았습니다. Tiler(15패스), Force Motion Blur와 Wide Time(17패스), Hair가 상대적으로 무겁습니다.

## 검증 범위

| 항목 | 결과 |
| --- | --- |
| `pack_plugin` 매니페스트 검사 | 71/71 통과 |
| glslangValidator 컴파일, 에뮬레이트 헤더 | 71/71 통과 |
| 헤드리스 Chromium WebGL2 1920x1080 렌더, 모드별 변형 렌더 검토 | 71/71 렌더. 트랜지션은 50% 지점, 시간 이펙트는 이동하는 레이어 시퀀스, 3D 이펙트는 카메라 궤도와 라이트 레이어로 검토 |
| AUREA 실기기 | format 3.1 기능(texture 파라미터 저장, visible_if, presets, sceneDepth)을 시험 플러그인으로 확인. 71종 개별 실기기 렌더는 미검증 |

실제 AUREA 헤더는 앱이 주입하므로 에뮬레이트 헤더와 다른 부분이 있으면 설치 시 오류가 날 수 있습니다. 오류 메시지에 파일과 줄 번호가 나오므로 그대로 알려 주시면 수정할 수 있습니다.

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite cycore
python3 tools/ccfx/preview.py --suite cycore --out /tmp/cc-preview
python3 tools/ccfx/preview.py --suite cycore --dest --only <트랜지션 slug들> --out /tmp/cc-preview
python3 tools/ccfx/preview.py --suite cycore --motion 24,0,8 --only <시간 이펙트 slug들> --out /tmp/cc-preview
python3 tools/ccfx/preview.py --suite cycore --cam 25,10 --only <shader3d slug들> --out /tmp/cc-preview
```
