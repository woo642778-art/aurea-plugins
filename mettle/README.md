# MX 플러그인 for AUREA (20종, Mettle 대응)

Mettle의 After Effects 도구 네 가지(Flux, FreeForm Pro, Mantra, ShapeShifter AE)의 기능을 AUREA 플러그인(GLSL 셰이더, shader3d)으로 독자 구현한 패키지입니다. Mantra는 원본처럼 효과별로 나눠 17종(16개 효과와 Globe Preview)으로 만들었습니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았습니다. 이름은 대응 관계를 바로 알 수 있도록 `MX` 접두어 뒤에 원본 이름을 붙였습니다(상표권은 해당 권리자에게 있습니다). 원본 제작자와 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/mx-all.zip`(20개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트는 **Plugins** 그룹의 `MX <카테고리>` 하위 분류(Mantra, Generate, 3D)에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, 텍스처 파라미터 저장소, layerImage, shader3d 레이어 연결). 버전 1.0.0.
- ID: `community.mxfx.<slug>`.
- 전체 크기: 개별 파일 합계 0.79 MB. 파라미터 합계 731개. 프리셋 합계 147개.
- 권한: 요청하지 않습니다.

## 목록

| 카테고리 | 이름 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 종류 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Mantra | MX Mantra Mobius Transform | Mantra Mobius Transform | `mobius-transform.aureaplugin` | 3 | 27 | 9 | shader | 26 KB |
| Mantra | MX Mantra Mobius Raw | Mantra Mobius Raw | `mobius-raw.aureaplugin` | 3 | 20 | 6 | shader | 26 KB |
| Mantra | MX Mantra Mobius Twirl | Mantra Mobius Twirl | `mobius-twirl.aureaplugin` | 3 | 17 | 6 | shader | 26 KB |
| Mantra | MX Mantra Mirrors | Mantra Mirrors | `mirrors.aureaplugin` | 3 | 17 | 7 | shader | 26 KB |
| Mantra | MX Mantra Repeater | Mantra Repeater | `repeater.aureaplugin` | 3 | 20 | 6 | shader | 26 KB |
| Mantra | MX Mantra Escher Droste | Mantra Escher Droste | `escher-droste.aureaplugin` | 3 | 21 | 6 | shader | 26 KB |
| Mantra | MX Mantra Hyperbolix | Mantra Hyperbolix | `hyperbolix.aureaplugin` | 3 | 30 | 6 | shader | 28 KB |
| Mantra | MX Mantra Turbulence | Mantra Turbulence | `turbulence.aureaplugin` | 3 | 18 | 6 | shader | 26 KB |
| Mantra | MX Mantra Circular Waves | Mantra Circular Waves | `circular-waves.aureaplugin` | 3 | 21 | 6 | shader | 26 KB |
| Mantra | MX Mantra Meridian Waves | Mantra Meridian Waves | `meridian-waves.aureaplugin` | 3 | 18 | 6 | shader | 26 KB |
| Mantra | MX Mantra Stretcher | Mantra Stretcher | `stretcher.aureaplugin` | 3 | 15 | 6 | shader | 26 KB |
| Mantra | MX Mantra Magnifying Glass | Mantra Magnifying Glass | `magnifying-glass.aureaplugin` | 3 | 32 | 6 | shader | 27 KB |
| Mantra | MX Mantra Chrome Spheres | Mantra Chrome Spheres | `chrome-spheres.aureaplugin` | 3 | 26 | 6 | shader | 28 KB |
| Mantra | MX Mantra Primitivz | Mantra Primitivz | `primitivz.aureaplugin` | 3 | 28 | 6 | shader | 28 KB |
| Mantra | MX Mantra Graphix | Mantra Graphix | `graphix.aureaplugin` | 3 | 24 | 6 | shader | 27 KB |
| Mantra | MX Mantra Spherify | Mantra Spherify | `spherify.aureaplugin` | 3 | 29 | 6 | shader | 27 KB |
| Mantra | MX Mantra Globe Preview | Mantra Globe Preview | `globe-preview.aureaplugin` | 3 | 17 | 6 | shader | 26 KB |
| Generate | MX Flux | Flux | `flux.aureaplugin` | 9 | 114 | 14 | shader3d | 72 KB |
| 3D | MX ShapeShifter | ShapeShifter AE | `shapeshifter.aureaplugin` | 32 | 89 | 13 | shader3d | 193 KB |
| 3D | MX FreeForm Pro | FreeForm Pro | `freeform-pro.aureaplugin` | 7 | 148 | 14 | shader3d | 52 KB |

## 구현 요약

모듈은 `tools/ccfx/mx_common.py`(구면 엔진), `mx_mantra.py`, `mx_flux.py`, `mx_shape.py`, `mx_freeform.py`입니다. ShapeShifter와 FreeForm Pro는 VX 스위트의 재질 라이브러리(`vx_mat.py`: 물리 기반 재질 30종, 환경 5종과 파노라마 환경, 키/필 조명)와 2면 점프 플러딩 거리장(`vx_3d.py`)을 공유합니다.

- **Mantra 공통(구면 엔진)**: 입력을 360도 등장방형(equirectangular) 영상으로 보고, 출력 픽셀마다 방향 벡터를 만들어 효과의 구면 변환을 거친 뒤 입력을 다시 읽습니다.
  - 입력: 360 등장방형 또는 평면 영상입니다. 평면 입력은 가상 화면으로 배치하고, 반사와 굴절에는 감싸기 환경을 씁니다.
  - 출력: 등장방형 또는 평면 시점(요, 피치, 롤, 화각)입니다.
  - 4단계 밉 피라미드와 방향 미분으로 필터 크기를 정해, 작은 행성처럼 강하게 축소되는 곳도 계단 현상이 없습니다.
- **Mobius Transform / Raw / Twirl**: 리만 구에서의 뫼비우스 변환입니다.
  - 동차 입체투영 좌표(분자, 분모 쌍)로 계산합니다. 그래서 대척점(무한대)에서도 값이 터지지 않습니다.
  - Transform: 임의 축 방향으로 다가가기(쌍곡형, 고정점은 축과 그 대척점), 회전(타원형), 줌과 회전 동시(록소드롬), 흐름(포물형)을 줍니다. 프리셋은 작은 행성, 웜홀, 지면 클로즈업, 무한 줌 등입니다.
  - Raw: 복소 계수 a, b, c, d를 직접 받습니다(행렬식 1로 정규화). 항등 변환에서 서서히 들어가는 양(Amount)이 있습니다.
  - Twirl: 두 고정점 A, B를 두고 A 주변은 한 방향, B 주변은 반대 방향으로 돌립니다(가우스, 선형, 균일 감쇠).
- **Mirrors**: 구면 만화경입니다. 임의 축 둘레의 N개 쐐기, 또는 정사면체, 정팔면체, 정이십면체 반사군 전체를 씁니다. 거울 회전과 속도, 내용 오프셋, 적도 거울이 있습니다.
- **Repeater**: 축 둘레로 파노라마를 반복합니다(등각 z^n 또는 각도만). 교대 미러, 회전, 안쪽으로 겹치는 반복(배율, 흐름 속도)이 있습니다. 평면 입력에서는 프레임 크기에 맞춘 반경을 씁니다.
- **Escher Droste**: 안쪽과 바깥 반지름 사이의 고리를 안쪽으로 끝없이 반복합니다. 복소 로그 회전으로 1~6가닥 나선을 만들 수 있고, 반복 방향 줌, 회전, 투명 영역을 더 깊은 복사본으로 채우기가 있습니다.
- **Hyperbolix**: 쌍곡 타일링입니다.
  - 화면을 {p,q} 다각형 또는 그 거울 삼각형으로 덮인 푸앵카레 원판으로 만듭니다(정확한 원 반전).
  - 타일마다 원천 중심 주변의 장면을 보여 줍니다. 쌍곡 이동과 회전(속도 포함), 원판 크기, 원천 각도와 줌을 조절합니다.
  - 야코비안으로 구한 쌍곡 거리로 경계선을 안티에일리어싱합니다.
- **Turbulence**: 3D 프랙탈 노이즈(부드러움, 능선, 컬 소용돌이)로 이음매 없는 구면 변위를 줍니다. 수평선 둘레 흐름과 수평/수직 치우침이 있습니다.
- **Circular Waves**: 원천 한두 개에서 퍼지는 동심 물결입니다. 두 원천은 간섭하고, 물결 기울기로 명암을 줍니다.
- **Meridian Waves**: 임의 축의 자오선과 위선을 따라가는 물결입니다. 각각의 진폭과 주파수, 속도, 비틀기, 극 조이기가 있습니다.
- **Stretcher**: 축 둘레로 구를 늘입니다(방사 거듭제곱 볼록/오목, 임의 각도의 옆 조이기, 축 쪽 이동).
- **Magnifying Glass**: 구면 어디에나 렌즈를 최대 3개 둡니다. 렌즈마다 평면 확대경, 구면 볼록, 어안 구, 축소 프로파일 중 하나를 고르고, 색수차, 테두리, 광택, 가장자리 어둡게 하기, 그림자를 줍니다.
- **Chrome Spheres**: 파노라마 안에 떠 있는 구를 레이트레이싱합니다. 배치는 고리, 구름, 나선, 벽, 하나 중에서 고릅니다. 재질은 상호 반사 최대 3회의 크롬, 굴절 2회의 유리, 박막 간섭 색의 비눗방울입니다.
- **Primitivz**: 파노라마 안의 레이마칭 입체 7종(정육면체, 구, 원환, 팔면체, 원통, 캡슐, 정사면체)입니다. 재질은 거울, 유리, 파노라마 감싸기, 파노라마 조명의 확산입니다.
- **Graphix**: 임의 축 둘레의 구면 선 그래픽입니다(위경도 격자, 이십면체 측지선, 고리, 광선, 점, 육각형, 록소드롬 나선). 글로, 그라디언트, 회전, 흔들림, 스텐실과 컷아웃을 포함한 합성 6가지가 있습니다.
- **Spherify**: 360 영상을 평면 화면 속 구로 만듭니다(지구본, 반사 거울 공, 굴절 크리스털 공, 크리스털은 이중 굴절). 배치는 하나, 줄, 격자, 무작위이고, 배경은 투명, 단색, 파노라마입니다.
- **Globe Preview**: 360 영상을 평면 화면으로 봅니다(직선 카메라, 등거리 어안, 작은 행성(입체투영), 거울 공, 회전한 등장방형). 15도 격자와 수평선 표시를 켤 수 있습니다.
- **MX Flux**: 볼륨 레이마칭으로 그리는 3D 프랙탈 불꽃입니다.
  - 형태 7종: Flame Fold, Sponge, Tetra Flame, Octa Flame, Mandel Fold, Spiral Flame, Kali Inversion(기본값).
  - 반복마다 접기, 돌연변이 2개(23종 중 선택, 교대 적용 가능), 회전, 전단 6축, 배율, 오프셋을 적용합니다. 진화(Evolution) 값으로 이 변환들이 천천히 바뀝니다.
  - 구조 3종:
    - Flow: 반복마다 궤도 반지름이 바뀐 양을 누적합니다. 연속적인 장이라 거친 스텝에서도 세부가 남습니다.
    - Filaments: 궤도 트랩(고리, 선, 평면, 껍질, 점)으로 실 모양을 만듭니다.
    - Dust: 거리 추정 기반입니다.
  - 대칭(미러, 방사, 팔면체)을 줄 수 있습니다.
  - 힘의 장: 구, 상자, 원환, 원통, 팔면체 또는 레이어 알파를 쓰고, 담기, 배제, 껍질, 끌어당기기 모드가 있습니다.
  - 색: 가지(불꽃 색), 트랩 거리, 반복 깊이, 중심 거리, 높이, 단색으로 칠합니다. 팔레트 11종과 사용자 그라디언트를 쓸 수 있습니다.
  - 조명: 자체 발광, HG 위상함수 단일 산란 키 라이트(방향 또는 라이트 레이어), 그림자 광학 깊이, 필 라이트.
  - 카메라: 컴프 카메라 또는 내장 궤도 카메라.
  - 렌더: 전체, 1/2, 1/4 해상도와 경계 보존 업샘플, 블룸, 부드러운 하이라이트 톤매핑.
- **MX ShapeShifter**: 레이어 알파를 실제 3D 입체로 만듭니다.
  - 형태: 압출, 앞/뒤 베벨(프로파일 9종, 사용자 커브 포함), 부풀리기, 속 빈 껍질.
  - 변형기: 비틀기(세로축 또는 가로축), 굽히기, 테이퍼, 물결.
  - 모핑: 두 번째 레이어 모양으로 바뀝니다. 대상 모양은 알파, 휘도, 반전 휘도, 알파×휘도와 임계값 중에서 고릅니다.
    - 방식: 블렌드, 볼록 블렌드, 디졸브, 스윕.
    - 이징과 자동 왕복을 지원하고, 모핑 중에 회전을 줄 수 있습니다.
  - 렌더링: 두 거리장(JFA)으로 2D 부호 거리를 얻고, 립시츠 보정 구 추적으로 그립니다.
  - 재질과 조명: 면, 베벨, 옆면, 뒷면마다 VX 재질을 고릅니다. 부드러운 그림자, 앰비언트 오클루전, 그림자 받이 바닥이 있습니다.
  - 출력: 3D, 원본 위, 원본 뒤, 노멀, 깊이, 매트.
- **MX FreeForm Pro**: 레이어를 컴프 카메라 안의 변형 가능한 3D 면으로 만듭니다.
  - 변위 원천:
    - 레이어(휘도, 알파, R, G, B) 또는 맵 레이어(배율, 중심, 반복)를 씁니다.
    - 절차 원천 6종: fBm, 능선 노이즈, 파도, 물결, 셀, 피라미드. 더하거나 곱으로 변조할 수 있고 애니메이션됩니다.
    - 매끄럽게 하기(별도 블러 패스), 대비, 중간점, 반전.
  - 제어 메시 5×5: 점마다 x, y 위치(화면에서 끌기)와 깊이를 주고, Catmull-Rom으로 보간합니다. 메시 양을 애니메이션할 수 있습니다.
  - 굽힘: 원통(가로 감기, 세로 감기), 구.
  - 렌더링: 테셀레이션 없이 픽셀마다 정확히 교차를 구합니다. 메시는 고정점 반복으로 역변환하고, 높이 함수의 부호 변화를 찾은 뒤 이분법으로 다듬습니다.
  - 프리미티브 모드: 격자 셀마다 도형 7종(정육면체, 구, 원통, 원뿔, 팔면체, 막대, 타일) 중 하나를 둡니다.
    - 높이가 압출, 크기, 깊이 이동 중 하나를 정합니다.
    - 기울기와 회전도 높이에 따라 바뀌고, 무작위 회전과 크기, 알파 기준 셀 생략을 지원합니다.
  - 제너레이터: 오프셋, 회전, 배율, 불투명도 감쇠를 준 복제본을 최대 6개 만듭니다.
  - 재질과 조명: 레이어 색을 쓰는 표면(거칠기, 금속성, 클리어코트, 자체 발광) 또는 VX 재질 30종을 씁니다. 뒷면 처리 4가지, 부드러운 자기 그림자, 오클루전이 있습니다.
  - 출력: 셰이딩, 노멀, 깊이, 높이 맵, 면 UV, 매트.

## 사실, 가정, 한계

사실(공개 자료에서 확인):
- Flux는 3D 볼륨 프랙탈 생성기입니다. 힘의 장(OBJ 형상), 돌연변이, 반복, 진화, 조명, 대칭, AE 카메라를 지원합니다.
- FreeForm Pro는 최대 400개 제어점의 메시 변형, 변위, 프리미티브, 제너레이터를 갖춘 3D 변형 도구입니다.
- Mantra VR은 360 영상용 효과 16종과 Globe Preview, Spherify를 제공합니다.
- ShapeShifter AE는 모양 사이 모핑과 베벨이 있는 3D 압출 도구입니다.

가정과 차이:
- 원본의 정확한 수식, 기본값, 파라미터 범위는 공개되어 있지 않습니다. 그래서 같은 목적을 내는 자체 수학으로 구현했고, 수치는 미리보기로 조정했습니다.
- Flux의 힘의 장은 OBJ 파일 대신 해석적 도형과 레이어 알파를 씁니다. AUREA 플러그인은 3D 모델 파일을 읽을 수 없기 때문입니다.
- FreeForm Pro의 제어점은 5×5(25개)입니다. 원본은 최대 400개입니다. 파라미터 슬롯 한도(shader3d 189칸) 안에서 다른 기능과 함께 넣을 수 있는 크기입니다. 변위는 픽셀 단위로 계산하므로 메시 해상도의 제한은 없습니다.
- Flux는 GPU 볼륨 렌더링이라 무겁습니다. 기본값은 1/2 해상도입니다. 미리보기(소프트웨어 렌더러) 기준으로 FreeForm Pro 프리미티브 모드는 프레임당 약 25초 걸렸습니다. 기기 GPU에서는 훨씬 빠를 것으로 예상하지만 측정하지 않았습니다.

## 다시 만들기

```
cd tools/ccfx
python3 build.py --suite mettle
python3 preview.py --suite mettle --only mobius-transform --pano
python3 preview.py --suite mettle --only shapeshifter --text
```
