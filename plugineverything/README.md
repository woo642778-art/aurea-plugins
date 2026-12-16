# PX 이펙트 플러그인 for AUREA (11종, 커뮤니티 AE 플러그인 대응)

After Effects용 커뮤니티/인디 플러그인 11종(AutoFill, Cartoon Moblur, Deep Glow 1.6, Deep Glow 2, DiscoText, Displacer Pro, Extrude, Shadow Studio 3, TextBox 2, Text Delay, Quick Chromatic Aberration 3)의 기능을 AUREA 플러그인(GLSL 셰이더)으로 독자 구현한 패키지입니다. 원본의 코드, 프리셋, UI, 문서 문장, 이미지는 사용하지 않았고, 이펙트 이름은 대응 관계를 바로 알 수 있도록 `PX` 접두어 뒤에 원본 제품/이펙트 이름을 그대로 붙였습니다(각 이름의 상표권은 해당 권리자에게 있습니다). 원본 제작자들과 무관합니다.

![preview](preview.jpg)

## 설치

1. `dist/`의 개별 `.aureaplugin` 파일 또는 `dist/px-all.zip`(11개 묶음, 압축 해제 후 사용)을 기기로 옮깁니다.
2. AUREA에서 **Effects > Plugins: install and manage > Install plugin**으로 설치합니다.
3. 이펙트 브라우저의 **Plugins** 그룹 안 `PX <카테고리>` 하위 분류에 나타납니다.

- 형식: 포맷 3.1(`visible_if`, 프리셋, layerImage 보조 입력, shader3d 장면 카메라). PX Text Delay와 PX Cartoon Moblur는 포맷 3.2(컴퓨트 버퍼)를 씁니다. 버전 1.0.0.
- ID: `community.pxfx.<slug>`.
- 전체 크기: 개별 파일 합계 0.9 MB. 파라미터 합계 416개. 프리셋 합계 80개.

## 목록

| 카테고리 | 이펙트 | 대응 원본 | 파일 | 패스 | 파라미터 | 프리셋 | 포맷 | 크기 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Light | PX Deep Glow | Deep Glow (1.6) | `deep-glow.aureaplugin` | 20 | 24 | 8 | 3.1 | 111 KB |
| Light | PX Deep Glow 2 | Deep Glow 2 | `deep-glow-2.aureaplugin` | 20 | 44 | 9 | 3.1 | 113 KB |
| Distort | PX Quick Chromatic Aberration 3 | Quick Chromatic Aberration 3 | `chromatic-aberration.aureaplugin` | 3 | 23 | 7 | 3.1 | 19 KB |
| Distort | PX Displacer Pro | Displacer Pro | `displacer-pro.aureaplugin` | 5 | 23 | 6 | 3.1 | 30 KB |
| Generate | PX AutoFill | AutoFill | `autofill.aureaplugin` | 26 | 42 | 7 | 3.1 | 164 KB |
| Text | PX DiscoText | DiscoText | `discotext.aureaplugin` | 31 | 36 | 6 | 3.1 | 193 KB |
| Text | PX TextBox 2 | TextBox 2 | `text-box.aureaplugin` | 9 | 63 | 9 | 3.1 | 57 KB |
| Text | PX Text Delay | Text Delay | `text-delay.aureaplugin` | 13 | 34 | 7 | 3.2 | 84 KB |
| Stylize | PX Cartoon Moblur | Cartoon Moblur | `cartoon-moblur.aureaplugin` | 1 + 컴퓨트 | 41 | 6 | 3.2 | 10 KB |
| Perspective | PX Shadow Studio 3 | Shadow Studio 3 | `shadow-studio.aureaplugin` | 8 | 33 | 9 | 3.1 | 48 KB |
| Perspective | PX Extrude | Extrude | `extrude.aureaplugin` | 16 | 53 | 6 | 3.1 (shader3d) | 94 KB |

## 구현 요약

공통부는 `tools/ccfx/px_common.py`(좌표 변환, 방향성 가우스 블러, 색 도우미)입니다. 모듈은 `px_glow.py`(Deep Glow 2종), `px_lens.py`(Chromatic Aberration, Displacer Pro), `px_fill.py`(AutoFill, DiscoText), `px_text.py`(텍스트 분할 엔진, TextBox, Text Delay), `px_motion.py`(Cartoon Moblur), `px_shadow.py`(Shadow Studio, Extrude)입니다.

- **PX Deep Glow / Deep Glow 2**: 역제곱 커널을 가우스 옥타브 10개의 합으로 근사한 물리 기반 글로우입니다. 중심은 강하고 꼬리는 길고 부드럽습니다.
  - 공통: 부드러운 임계값(knee), 노출, 감쇠 지수(1 = 역제곱), 임의 각도의 비등방 비율, 색수차 3모드, 틴트 3모드, 글로우 마스크 레이어, 합성 5모드, 알파 처리, 디더링.
  - Deep Glow 2 추가: 채널별 반경 배율(분광 확산), 거리에 따른 3색 틴트, 다른 레이어를 광원으로 쓰는 이미지 기반 글로우, 넓은 글로우가 비추는 렌즈 먼지(절차적 또는 먼지 레이어), 색상을 보존하는 시네마틱 톤매퍼.
- **PX Quick Chromatic Aberration 3**: 크기, 오프셋, 회전, 렌즈 왜곡, 기울임을 따라 최대 64회 다시 표본하고 색상 가중치를 줍니다.
  - 채널별 에너지 정규화로 평탄한 영역은 원래 색을 유지합니다.
  - 360도 색상 호, 고전 RGB 모드, 보호 중심이 있는 방사 감쇠, 점점 커지는 블러, 디더링, 투명 처리 4모드, 가장자리 모드.
- **PX Displacer Pro**: 두 채널 이동(중앙 기준 또는 양수), 노멀 맵, 기울기 굴절, 맵이 구동하는 피벗 기준 회전/크기.
  - 맵 블러, 크기, 오프셋, 타일링.
  - 반복 이류, 채널별 분산, 회전 격자 슈퍼샘플링, 가장자리 4모드.
- **PX AutoFill**: 레이어 모양 안에서 퍼지는 채움 애니메이션입니다.
  - 측지 거리 엔진: 광선 전파를 거친 단계에서 고운 단계로 진행합니다. 최대 4개 성장점 또는 가장자리에서 시작하고, 떨어진 섬으로 점프하며(점프 비용 조절), 속도 맵을 따릅니다.
  - 타이밍: 진행도 맞춤(Fit) 또는 일정 속도.
  - 노이즈가 움직이는 유기적 전선, 채움 색 모드(원본 노출, 단색, 나이, 거리, 성장점별 색), 트레일 모드, 모양을 따르는 등고선, 전선 글로우.
- **PX DiscoText**: 텍스트나 로고의 윤곽을 글자별, 윤곽선별 경로로 펼쳐 트림 경로처럼 그립니다.
  - 얇은 윤곽 고리 위에서 라벨, 진행 방향, 고리 길이를 함께 전파합니다. 각 점은 윤곽선에 투영되어 0..1 경로 매개변수를 얻습니다. 그래서 글자 V, X, 3, D 같은 형태에서도 경로가 끊김 없이 이어집니다.
  - 시작, 끝, 오프셋, 순서 모드가 있는 스태거, 이동(Travel) 모드와 꼬리 페이드.
  - 캡(Butt, Square, Round), 대시, 테이퍼, 경로를 따른 그라디언트.
  - 획 후 채움 공개, 변형과 지연이 있는 복제 최대 3개.
  - 보기 모드: 결과, 경로 매개변수, 경로, 경로 방향, 경로 길이(진단용).
- **텍스트 분할 엔진 (TextBox, Text Delay 공통)**: 텍스트 엔진에 접근하지 않고 레이어 알파에서 줄, 단어, 글자를 찾습니다. 줄 병합 간격, 단어 간격(줄 높이 대비 %), 글자 병합 간격(i의 점 같은 분리된 획을 묶음)을 조절할 수 있습니다.
- **PX TextBox 2**: 각 줄, 각 단어 또는 블록 전체 뒤에 상자를 자동으로 만듭니다.
  - 모양 7가지: 사각형, 둥근 사각형(모서리별 반경), 알약, 타원, 밑줄, 모서리 괄호, 형광펜.
  - 네 변 각각의 여백, 줄 높이(측정, 균일, 고정), 오프셋, 크기, 회전, 기울임.
  - 그라디언트 채움, 테두리(정렬, 정확한 둘레 기준 트림, 대시), 부드러운 그림자.
  - 스태거 애니메이션: 크기, 와이프, 페이드, 테두리 후 채움. 이징 6종.
  - 합성: 텍스트 뒤, 상자만, 녹아웃, 클립. 텍스트 재색칠.
- **PX Text Delay**: 이펙트 자체의 위치, 크기(가로/세로), 회전, 기울임, 불투명도, 블러, 자간, 틴트, 색상 값을 키프레임으로 움직이면, 각 글자, 단어 또는 줄이 순서에 따라 늦게 그 움직임을 재생합니다.
  - 값은 매 프레임 GPU 링 버퍼(포맷 3.2 컴퓨트, 2048 프레임)에 기록되므로 어떤 키프레임과 이징도 그대로 지연됩니다.
  - 순서: 앞에서, 뒤에서, 가운데에서 밖으로, 양끝에서 안으로, 무작위. 무작위 지연과 범위 지정.
  - Sequence In / Out 모드는 키프레임 없이 진행도로 같은 값을 향해/에서 애니메이션합니다.
  - 글자별 피벗, 타일 분할 렌더링, 블러, 지연된 움직임에서 계산한 실제 모션 블러.
- **PX Cartoon Moblur**: 이펙트 자체의 위치, 크기, 회전, 불투명도 키프레임을 매 프레임 GPU 링 버퍼(1024 프레임)에 기록하고 최근 경로를 정확히 재생합니다.
  - 스미어: 끝이 가늘어지는 연속 번짐. 레이어 색, 단색, 그라디언트. 흔들리는 가장자리.
  - 에코: 불투명도/크기 감쇠와 틴트.
  - 스피드 라인: 실루엣 뒤 무작위 차선에 그리며, 홀드마다 바꿀 수 있습니다.
  - 속도 방향 스쿼시 앤 스트레치(면적 보존), "투(on twos)" 홀드.
- **PX Shadow Studio 3**: 레이어 알파에서 방향광 또는 점광원의 그림자를 만듭니다.
  - 드롭: 거리, 크기, 확산.
  - 롱: 광원 반대쪽으로 쓸어 내며, 거리에 따라 부드러움이 커집니다.
  - 캐스트(바닥): 자동 접지선, 길이, 방향, 바닥 원근 평탄화, 원근 테이퍼, 높이에 따른 부드러움과 페이드, 접촉 그림자.
  - 레이트레이스: 둥근 높이장을 만들고 반그림자가 있는 부드러운 그림자를 바닥과 레이어 위에 드리웁니다.
  - 내부 그림자.
  - 색: 단색, 레이어 색, 가까운 곳에서 먼 곳으로 가는 그라디언트. 확률적 표본과 노이즈 제거.
- **PX Extrude**: 컴프 카메라 안의 실제 3D 압출입니다(shader3d).
  - 점프 플러딩 거리장으로 만든 판을 스피어 트레이싱합니다. 앞/뒤 베벨을 따로 지정합니다(Flat, Chamfer, Round, Cove, Step).
  - 압출 방향(뒤, 가운데, 앞), 오프셋, 회전, 초당 회전(Spin), 크기.
  - 앞면은 레이어 자체(조명 적용 여부 선택). 옆면은 레이어 가장자리 색을 늘이거나 단색/그라디언트/띠. 베벨과 뒷면 재질 별도.
  - 키 라이트(각도 또는 연결한 라이트 레이어), 필, 앰비언트, 스페큘러, 거칠기, 스튜디오 반사, 림, 부드러운 자기 그림자, 앰비언트 오클루전, 노출, 품질.
  - 출력: 압출만, 레이어 위 합성, 매트.

## 원본과 다른 점

사실:
- 원본은 공개되지 않은 상용 코드이므로 픽셀 단위로 같은 결과는 보장할 수 없습니다.
- AUREA 플러그인은 레이어의 변형(Transform) 속성이나 텍스트 엔진(글자 단위 데이터, 마스크 경로, 셰이프 경로)을 읽을 수 없습니다. 그래서 다음처럼 대응했습니다.
  - PX Text Delay와 PX Cartoon Moblur는 레이어 변형 대신 **이펙트 안의 변형 파라미터**에 키프레임을 줘야 합니다. 이펙트가 레이어 이미지를 직접 움직입니다.
  - PX TextBox 2, PX Text Delay는 알파에서 글자와 줄을 찾습니다. 서로 닿은 글자는 한 글자로 묶이고, 줄 간격이 매우 좁으면 줄이 합쳐질 수 있습니다. 분할 파라미터로 조절합니다.
  - PX DiscoText는 벡터 경로가 아니라 래스터 윤곽에서 경로를 복원합니다. 1~2 픽셀보다 가는 획이나 아주 작은 글자에서는 경로가 끊기거나 합쳐질 수 있습니다.
- PX Text Delay, PX Cartoon Moblur는 포맷 3.2 컴퓨트 버퍼로 지난 프레임 값을 기록합니다(`resetOnParameterChange: false`, 체크포인트 30프레임). AUREA 규격상 탐색(seek) 시 엔진이 가장 가까운 체크포인트에서 다시 시뮬레이션하므로 순차 재생과 같은 결과가 나옵니다. 값이나 키프레임을 편집하면 체크포인트가 무효화되어 레이어 시작부터 다시 계산하므로, 편집 직후 한 번은 느릴 수 있습니다. 기기가 컴퓨트를 지원하지 않으면(`AUREA_COMPUTE_VALID`가 거짓) 지연 없이 현재 값만 적용한 단순 결과를 그립니다.
- PX Extrude는 무거운 이펙트입니다. 미리보기에서는 Quality를 낮추고 자기 그림자/AO를 끄면 빨라집니다.
- 각도 파라미터는 AUREA 규격대로 UI에서 도(degree)로 입력하고 셰이더에서는 라디안으로 받습니다.

추정(검증하지 못함):
- 컨트롤 이름, 기본값, 범위는 제품 지식과 공개 소개 자료에 근거해 구성했습니다. 원본 문서를 직접 대조하지 않았으므로 일부 항목의 이름, 범위, 단위가 원본과 다를 수 있습니다.
- 실제 기기(모바일 GPU)의 프레임 시간은 측정하지 못했습니다. 소프트웨어 렌더러 기준 1920x1080 한 프레임이 대부분 1~2초, PX Extrude와 PX Cartoon Moblur는 3~4초이며, 이 수치는 GPU 성능을 대표하지 않습니다.

## 다시 빌드하기

```
python3 tools/ccfx/build.py --suite plugineverything
python3 tools/ccfx/preview.py --suite plugineverything --out /tmp/px-preview
python3 tools/ccfx/preview.py --suite plugineverything --only text-box,text-delay --text --lines --out /tmp/px-preview
python3 tools/ccfx/preview.py --suite plugineverything --only cartoon-moblur --text --time 0.55 \
    --anim "positionX=0:-500/1:500;positionY=0:150/0.5:-100/1:150" --out /tmp/px-preview
```

`--text`는 투명 배경의 텍스트 레이어를, `--lines`는 세 줄 텍스트를 원본으로 씁니다. `--anim`은 이펙트 파라미터 키프레임(`id=시간:값/시간:값`)을 주고, 컴퓨트 버퍼는 0초부터 순차 시뮬레이션됩니다. `--prof`는 패스별 시간을 출력합니다.
