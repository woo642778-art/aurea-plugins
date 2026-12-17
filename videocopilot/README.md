# VX 이펙트 플러그인 for AUREA (7종, Video Copilot 대응)

Video Copilot 도구 7종(Element 3D, Pro Shaders 1/2, Optical Flares, Saber, Heat Distortion, Twitch, VC Color Vibrance)의 기능을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. Video Copilot의 코드, 프리셋, 렌즈 파일, 모델, 셰이더, 텍스처, UI, 문서 문장은 사용하지 않았고, 이펙트 이펙트 이름은 After Effects에 표시되는 원본 이름과 똑같이 붙였습니다(검색도 원본 이름으로 됩니다)(각 이름의 상표권은 해당 권리자에게 있습니다). Video Copilot과 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/Video Copilot.zip`(7개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `Video Copilot <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, shader3d 장면 카메라, 장면 깊이, 프레임 히스토리). 버전 1.0.0.
- ID: `community.vxfx.<slug>`.
- 전체 크기: 개별 파일 합계 1.0 MB. 파라미터 합계 436개. 프리셋 합계 67개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Color | VC Color Vibrance | VC Color Vibrance | `color-vibrance.aureaplugin` | 1 | 15 | 7 | 17 KB |
| Distort | Video Copilot Heat Distortion | Heat Distortion | `heat-distortion.aureaplugin` | 2 | 28 | 6 | 34 KB |
| Stylize | Video Copilot Twitch | Twitch | `twitch.aureaplugin` | 1 | 44 | 6 | 19 KB |
| Light | Video Copilot Saber | Saber | `saber.aureaplugin` | 14 | 62 | 9 | 212 KB |
| Light | Optical Flares | Optical Flares | `optical-flares.aureaplugin` | 9 | 130 | 13 | 141 KB |
| 3D | Element 3D | Element 3D | `element-3d.aureaplugin` | 21 | 118 | 14 | 338 KB |
| 3D | Pro Shaders (material library, 2.5D) | Pro Shaders 1 / 2 | `pro-shaders.aureaplugin` | 17 | 39 | 12 | 265 KB |

파일 이름(slug)도 원본 이름에 맞췄습니다. 이전 버전의 `energy-beam`, `lens-flares`, `lens-flare-auto`, `objects-3d`, `material-surface`는 각각 `saber`, `optical-flares`(Auto 통합), `element-3d`, `pro-shaders`로 바뀌었습니다. 플러그인 ID가 바뀌므로, 이전 버전을 설치했다면 새 버전을 설치한 뒤 이전 것은 지워도 됩니다.

## 구현 요약

공통부는 `tools/ccfx/vx_common.py`(OKLab, 점프 플러딩 거리장)와 `tools/ccfx/vx_mat.py`(재질 라이브러리, 환경광)입니다. 모듈은 `vx_fx.py`(Color Vibrance, Heat Distortion, Twitch), `vx_saber.py`(Energy Beam), `vx_flare.py`(Lens Flares 2종), `vx_3d.py`(3D Objects, Material Surface)입니다.

- **Element 3D (Element 3D 대응)**: AUREA 장면 카메라(`aurea_ray`)에서 광선을 쏘는 스피어 트레이싱 렌더러입니다. 컴프 카메라를 움직이면 3D 레이어처럼 따라 움직입니다.
  - 형상: 레이어 알파(텍스트, 로고) 압출, 또는 13가지 해석적 입체(구, 둥근 상자, 토러스, 원기둥, 원뿔, 캡슐, 팔면체, 피라미드, 튜브, 기어, 별 기둥, 코인, 정이십면체).
  - 압출: 양면 점프 플러딩 거리장으로 만듭니다. 각 가장자리 텍셀의 안티앨리어싱 알파로 경계를 서브픽셀 위치에 두고, 3x3 평활 패스를 거친 뒤 쌍선형으로 읽습니다. 그래서 옆면에 계단 줄무늬가 생기지 않습니다.
  - 베벨: 6가지 프로파일(Flat, Chamfer, Round, Cove, Step, Inset Face). 앞면만 또는 앞뒤 모두에 적용할 수 있습니다.
  - 변형기: 비틀기, 굽히기, 테이퍼, 노이즈 변위.
  - 복제기: 최대 256개 인스턴스를 9가지 배치(단일, 선, 평면 격자, 상자 격자, 링, 구, 나선, 무작위 상자, 원통)로 놓습니다.
    - 무작위 위치, 회전, 크기, 색상.
    - 방향 모드 4가지.
    - 궤도 회전, 파동, 표류, 폭발과 회전.
    - Animate In: 4가지 스타일과 5가지 순서, 스태거.
    - 각 광선은 경계 구와 슬랩 상자를 지나는 인스턴스만 정렬해 최대 6개까지 행진하므로, 인스턴스가 많아도 쓸 수 있습니다.
  - 재질: 앞면 재질과 베벨/측면 재질을 따로 지정합니다. 레이어 색을 앞면에 쓸 수 있습니다. 텍스처 레이어를 평면, 삼면, 구면, 원통으로 투영해 색, 발광, 범프, 거칠기로 씁니다.
  - 조명: 키 라이트(각도 지정 또는 3D 라이트 레이어 연결), 필 라이트, 이미지 기반 조명(절차적 스튜디오 5종 또는 파노라마 레이어, 사전 블러 2단), 레이 마칭 소프트 섀도, 앰비언트 오클루전, 오브젝트 간 반사와 바닥 반사, 굴절.
  - 바닥: 그림자 캐처, 그림자+반사 캐처, 솔리드 바닥.
  - 기타: AUREA 3D 레이어의 장면 깊이에 의한 가림, 거리 안개, 글로우.
  - 출력 8가지: 합성, 오브젝트만, 환경 배경, 더하기, 알파 매트, 깊이 패스, 노멀 패스, AO 패스.
  - 모든 광선(카메라, 그림자, 반사, 바닥 탐사)이 하나의 수집/행진 루프를 지나고 모든 적중점이 한 번의 재질 평가와 셰이딩을 거치도록 짰습니다. 그래서 장면 코드가 프로그램에 한 번만 들어가고, 셰이더 컴파일 부담이 작습니다.
- **재질 라이브러리 (Pro Shaders 대응)**: 독자 레시피 30종입니다.
  - 목록: 유광/무광 플라스틱, 고무, 크롬, 금, 브러시드 스틸과 금, 구리, 해머드 브론즈, 새틴 실버, 메탈릭 플레이크와 클리어코트의 자동차 도장, 펄, 카본 직조, 투명/색/불투명 유리, 세라믹, 대리석, 콘크리트, 나무, 네온, 홀로그램, 금박, 흑요석, 아노다이즈, 체크판, 툰, 발광 격자, 용암, 얼음.
  - 셰이딩 모델: GGX 미세면 반사(Schlick 프레넬, Smith 가시성), 금속 다중 산란 보정, 클리어코트, 박막 간섭, 투과, 발광, 해석적 환경 BRDF.
- **Pro Shaders (material library, 2.5D)**: 같은 재질과 조명을 2D 레이어에 입힙니다.
  - 알파가 높이장이 됩니다: 안쪽/바깥쪽 베벨, 엠보스, 필로 엠보스, 프로파일 6종, 면 볼록.
  - 서브픽셀 거리장에서 노멀을 구합니다.
  - 골짜기 오클루전, 베벨 자기 그림자, 드롭 섀도.
- **Optical Flares (Optical Flares 대응)**: 광축 위에 13가지 요소 계열(글로우, 코어, 스트릭, 광선, 스파이크, 색수차 헤일로, 조리개 다각형 고스트, 아이리스 군집, 후프, 오브, 스파클, 스트라이프, 글린트)을 놓습니다.
  - 2D 점 또는 3D 라이트/널을 따라갑니다.
  - 가림 레이어 면적 표본, 가장자리 감쇠, 깜박임, 렌즈 먼지.
  - Source(원천): 광원 위치(2D 점 또는 3D 라이트/널), 이미지 하이라이트, 둘 다. 원본처럼 하나의 이펙트입니다(이전의 별도 Auto 플러그인을 통합).
  - 이미지 하이라이트 원천: 부드러운 임계값으로 밝은 부분을 골라 광학 중심으로 반사한 고스트 사슬(최대 8개, 방사형 색수차, 색 입히기, 블러), 헤일로, 회전하는 스타버스트, 렌즈 먼지, 아나모픽 스트릭으로 만듭니다. Render의 "Highlights Bright Pass"로 고른 영역을 확인합니다.
- **Video Copilot Saber (Saber 대응)**:
  - 경로: 선, 경로 점(최대 8개, Catmull-Rom), 원/호, 둥근 사각형, 다각형/별, 레이어 가장자리/채움(거리장).
  - 트림과 루프 오프셋, 테이퍼.
  - 코어, 내부 글로우, 로렌츠 헤일로와 백열 전이.
  - 흐름/전기/불꽃 왜곡과 깜박임.
- **Video Copilot Heat Distortion**: 기울기/소용돌이 fbm 장, 열원 6개, 굴절 블러, 분광, 밝기 상승.
- **Video Copilot Twitch**: 이벤트 스케줄에 따라 블러, 색, 빛, 크기, 미끄러짐(RGB 분리, 모션 블러), 시간(히스토리) 연산자를 무작위로 터뜨립니다.
- **VC Color Vibrance**: OKLab 채도 공간의 바이브런스입니다. 무채색 편향, 하이라이트/섀도/피부 보호, 범위 지정, 색역 보호를 지원합니다.

## 원본과 다른 점

사실:
- 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- AUREA 플러그인은 모델 파일(OBJ, C4D)을 읽을 수 없습니다. VX 3D Objects의 형상은 레이어 압출과 해석적 입체로 한정됩니다. 원본의 모델 라이브러리, 멀티 그룹(그룹 5개), 입자 레이어 기반 복제, 텍스처 UV 맵은 없습니다.
- 복제 인스턴스는 최대 256개이며, 한 광선이 동시에 다루는 인스턴스는 6개입니다. 아주 촘촘한 배치에서는 먼 인스턴스가 가려진 쪽 일부를 놓칠 수 있습니다.
- 굴절은 효과가 적용된 레이어의 배경만 비춥니다. 다른 인스턴스를 통과한 굴절은 계산하지 않습니다.
- Pro Shaders는 원래 Element 3D용 재질 프리셋 팩입니다. 여기서는 원본 재질 파일 대신 독자 절차적 재질 30종으로 대응했고, 2D 레이어용 Material Surface를 추가로 만들었습니다.
- VX 3D Objects는 무거운 이펙트입니다. 미리보기에서는 Render Quality를 Draft로 낮추고 반사/그림자를 끄면 빨라집니다.

추정(검증하지 못함):
- 컨트롤 이름, 기본값, 범위는 제품 지식에 근거해 구성했습니다. Video Copilot 문서를 직접 읽지 않았으므로 일부 항목의 이름, 범위, 단위가 원본과 다를 수 있습니다.
- 실제 기기(모바일 GPU)에서 VX 3D Objects의 프레임 시간은 측정하지 못했습니다. 소프트웨어 렌더러 기준 1920x1080 한 프레임이 약 15초이며, 이 수치는 GPU 성능을 대표하지 않습니다.

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite videocopilot
python3 tools/ccfx/preview.py --suite videocopilot --out /tmp/vx-preview
python3 tools/ccfx/preview.py --suite videocopilot --only element-3d,pro-shaders --text --out /tmp/vx-preview
```

`--text`는 투명 배경의 텍스트 레이어를 원본으로 씁니다(압출, 베벨 확인용). `--prof`는 패스별 컴파일/그리기 시간을 출력합니다.
