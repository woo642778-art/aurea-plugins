# 다음 배치 준비 인벤토리: AI(2) · 트래킹(3) · 3D(4) · 시간 방향(5)

작성: 2026-12-27. 구현이 아니라 판정·설계 입력 마련이 목적이다.
모델 가중치 다운로드, STATE.md 수정, 푸시, 설치는 하지 않았다.

근거 문서: `editor/STATE.md` 배치 순서 2~5,
`~/workspace/absentmotion-editor/docs/DESIGN.md` 5장,
`editor/docs/TRUE_MOTION.md`(소스 접근 불가, 링크 대기, 병합 금지),
`docs/useless_removal_2026-12-27/REMOVED.md`(제거 87개 원본 목록),
`editor/constraint-inventory.json`(변환본 2,533개),
`editor/docs/HOST_EXTENSION.md`(히스토리 캐시 현행 의미론).

전제 (DESIGN.md 기록): AbsentMotion 베이스에는 이미 모션/얼굴/오브젝트
트래킹, 배경 제거, AI 슬로모, 자막(whisper.cpp), 3D 카메라·라이트·모델,
로토스코핑 마스크가 있다. 따라서 아래 배치는 "없는 기능을 새로 만드는 것"이
아니라 (a) 베이스 기능을 우리 플러그인 형식/워크플로에 연결하고
(b) 제거했던 이펙트를 실제 기능으로 재도입하는 것이다. 단, 베이스 기능의
실제 품질·API 표면은 아직 코드로 검증하지 않았다(설계 문서 기록 기준).
각 배치 착수 시 첫 작업은 베이스 해당 모듈의 실제 인터페이스 확인이다.

공통 원칙: 플러그인 ID·파라미터 ID·enum 순서·프리셋 ID 보존, 원본 컨트롤
먼저·원본 순서, 모델/에셋은 패키지 NOTICE에 출처·라이선스 기록,
상용 벤더 가중치(Topaz 등) 사용 금지, 추론 결과는 프로젝트 캐시에 저장해
재생 시 재추론하지 않는다(DESIGN 2.4).

---

## 배치 2: AI 계열 재도입

### 2.1 대상 확정

제거분 재도입 22개 + 현 카탈로그의 ML 명칭 이펙트 실추론 전환 37개.
깊이/얼굴 계열은 제거된 적이 없고(REMOVED.md에 없음) 고전 CV 흉내로
카탈로그에 남아 있으므로 "재도입"이 아니라 "실추론 전환"으로 분류한다.

**(A) 제거분 재도입 22개** (REMOVED.md 기준, 폴더는 소스 아카이브에서 복원)

Topaz 21개: Adjust AI, DeNoise AI, Gigapixel AI, JPEG to RAW AI, Mask AI,
Photo AI, Sharpen AI, Topaz Adjust, Topaz B&W Effects, Topaz Clarity,
Topaz Clean, Topaz Detail, Topaz Glow, Topaz Impression, Topaz Lens Effects,
Topaz ReMask, Topaz Simplify, Topaz Star Effects, Topaz Texture Effects,
Video AI, Video Enhance AI. + Roto Brush 1개.

기능 판정으로 3분류한다. 전부 ML이 필요한 것은 아니다:

| 분류 | 대상 | 구현 경로 |
|---|---|---|
| ML 필수 (9) | Gigapixel AI, Video AI, Video Enhance AI, DeNoise AI, Sharpen AI, Photo AI, JPEG to RAW AI, Mask AI, Topaz ReMask | 아래 모델 후보 연결 |
| ML 보조 (2) | Topaz Clean, Adjust AI | 디노이즈/톤 모델 + 셰이더 후처리 |
| 셰이더로 충분 (10) | Topaz Adjust, B&W Effects, Clarity, Detail, Glow, Impression, Lens Effects, Simplify, Star Effects, Texture Effects | 모델 없이 v2 셰이더 재작성. 배치 10(나머지 셰이더)으로 넘겨도 됨 |
| 인터랙티브 세그멘테이션 (1) | Roto Brush | 프롬프트 세그멘테이션 + 시간 전파(아래) |

주의: 재도입 시 이름은 원본 검색 가능하게 유지하되, Topaz 가중치가 아닌
공개 모델임을 설명에 명시한다(비제휴 문구, DESIGN 4.3).

**(B) 현 카탈로그 실추론 전환 37개** (constraint-inventory에서 ML 명칭 기준 확정)

- 깊이 (7): BCC+ Depth Map ML, BCC+ Depth Wipe ML, AI Depth of Field(BASKl),
  Depth Scanner(Blace), Resolve Depth Map, AI Relight(BASKl, 깊이+노멀),
  Resolve Relight
- 얼굴/피부 (12): BCC+ Face ML, Resolve Face Refinement, Face 3D, FacePro,
  BCC+ Beauty Studio, BCC+ Skin Tone, Pro Skin Retouch, Skin Touch Up,
  Portraiture, Beauty Box, Resolve Beauty, Resolve Ultra Beauty
- 매트/오브젝트 (3): BCC+ Matte Refine ML, Quick Matte(BASKl),
  Resolve Object Removal
- 복원/업스케일/스타일 (10): BCC+ DeNoise ML, ScaleUp, DeepClear, ClearPlus,
  ContrastUp, ColorX, StyleX, Crates Video Upscaler,
  Detail-preserving Upscale, Camera-Shake Deblur
- 리라이트 (4): BCC+ ReLight, ReLight(Tiffen), Crates Height Relight,
  Raytracing Relight
- 시간 (1): SpeedX (프레임 보간 — 배치 5와 공유)

합계 37개. 이 중 깊이·얼굴·매트 계열은 모델 1개가 여러 이펙트를 먹이는
구조라, 모델 연결 1회로 다수가 동시에 실기능이 된다.

### 2.2 Core ML 공개 모델 후보 (라이선스 확인된 것만)

2026-12-27 웹 검색으로 라이선스 문구를 확인한 후보만 올린다.
가중치는 다운로드하지 않았다. Core ML 변환(.mlpackage)은 착수 시
coremltools로 직접 변환하고 변환 스크립트+원본 해시를 패키지에 기록한다.
타인이 변환한 Core ML 패키지는 출처 검증 부담이 커서 1순위로 두지 않는다.

| 기능 | 후보 | 라이선스 (확인 근거) | 비고 |
|---|---|---|---|
| 깊이 추정 | Depth Anything V2 **Small** (24.8M) | Apache-2.0. 단 Base/Large/Giant는 CC-BY-NC-4.0이라 **사용 금지** | 상대 깊이. 메트릭 변형은 라벨 충돌 보고가 있어 보류 |
| 업스케일 | Real-ESRGAN (x4plus, realesr-general-x4v3) | BSD-3-Clause (저장소 LICENSE). 가중치 별도 명시 없음 — 릴리스 자산으로 배포됨을 기록 | general-x4v3는 경량(≈4.9MB), 타일링 필요 |
| 디노이즈/디블러 | NAFNet width32 (SIDD 디노이즈, GoPro 디블러) | MIT (코드·가중치) | 입력 크기 제약(16 배수 등) 타일링으로 흡수 |
| 프레임 보간 | Practical-RIFE (4.25 / 4.25.lite) | MIT (README: 모델 링크 콘텐츠도 동일 MIT) | Video AI/SpeedX/슬로모. 베이스 AI 슬로모와 중복 확인 필요 |
| 인물 매팅 | MODNet | Apache-2.0 (README: 코드·모델·데모) | 트리맵 없는 인물 전용. Mask AI/ReMask/Roto 보조 |
| 범용 배경 제거 | U²-Net (u2net / u2netp) | Apache-2.0 | 현저 객체 세그멘테이션. 베이스 배경 제거와 중복 확인 필요 |
| 얼굴 랜드마크 | MediaPipe Face Landmarker / Face Mesh (478점) | Apache-2.0 (모델 카드) | Face ML/뷰티/피부 계열의 공통 입력. Apple Vision 얼굴 랜드마크도 대안(모델 동봉 불필요) |
| 인물 분할 | MediaPipe Selfie Segmentation / Multiclass | Apache-2.0 (모델 카드) | 멀티클래스: 배경/머리/피부/얼굴/옷. Apple Vision 인물 세그멘테이션도 대안 |
| 프롬프트 세그멘테이션 | MobileSAM | Apache-2.0 (코드·가중치) | Roto Brush 스트로크→마스크. 시간 전파는 자체 구현 필요 |
| 인페인팅/오브젝트 제거 | LaMa (big-lama) | Apache-2.0 (저장소). 가중치 별도 라이선스 파일 없음 — 유지보수자 답변 기준 Apache-2.0, 명시 요청 이슈 열려 있음 | Resolve Object Removal, Witness Protection류. 가중치 라이선스 명시 부재를 리스크로 기록 |
| 얼굴 복원 | GFPGAN v1.4 | 본체 Apache-2.0이나 LICENSE에 StyleGAN2(비상용)·DFDNet(CC BY-NC-SA) 제3자 구성요소 명시, 학습 데이터 FFHQ도 CC BY-NC-SA | **보류 권장**: 구성요소 라이선스가 섞여 있어 Photo AI 얼굴 복원은 1차 범위에서 제외하거나 법률 검토 후 결정 |

제외/주의 목록 (후보로 올리지 않음):
- Depth Anything V2 Base/Large/Giant: CC-BY-NC-4.0.
- Robust Video Matting(RVM): GPL-3.0 계열이라 동봉 부적합(확인 후 제외 판단 유지).
- CodeFormer 등 S-Lab 라이선스(비상용) 얼굴 복원.
- BRIA RMBG 등 CC BY-NC 배경 제거.
- SAM 2: Apache-2.0이나 크기·비디오 메모리 구조가 iPad 온디바이스에 무겁다.
  Roto 시간 전파 품질이 MobileSAM+자체 전파로 부족할 때 재검토.

Apple 프레임워크 우선 검토: Vision(얼굴 랜드마크, 인물 세그멘테이션,
옵티컬 플로우)과 Core ML 자체 모델 중, 동봉 크기·라이선스 부담이 없는
Vision으로 되는 기능은 Vision을 1순위로 한다. 단 Android/데스크톱 공통
경로가 필요하면 MediaPipe 계열로 통일한다(DESIGN 2.4의 ONNX 병행 방침).

### 2.3 호스트 요구사항 (배치 2 착수 전제)

1. ML 패스 타입: 패스 그래프에 `ml` 패스 선언(모델 참조, 입력 매핑,
   출력 텍스처/마스크/랜드마크 배열). 셰이더 패스가 그 출력을 샘플링.
2. 비동기+캐시: 추론은 프레임 단위 캐시 키(레이어, 이펙트, 프레임,
   파라미터 해시, 모델 버전). 스크럽 중에는 캐시 히트만 표시하고
   미스는 저해상도 플레이스홀더 → 완료 시 교체.
3. 타일링: 업스케일/복원 계열은 고정 입력 크기 모델이 많아 호스트가
   타일 분할·겹침 블렌딩을 제공해야 이펙트별 중복 구현이 없다.
4. 해상도 정책: 프리뷰는 다운스케일 추론, 내보내기는 풀 해상도.
   모델별 최대 입력과 배율을 매니페스트에 선언.
5. Roto Brush 전용: 스트로크 입력 UI(전경/배경 브러시), 키프레임 전파
   (앞뒤 프레임 마스크 전파 + 수정 스트로크), 매트 정제(페더/초크).
   베이스 로토스코핑 마스크와 합치는 방향이 자연스럽다.

### 2.4 막힌 것

- GFPGAN 구성요소 라이선스 혼재 → 얼굴 복원 보류.
- LaMa 가중치 라이선스 명시 부재 → 사용 시 NOTICE에 근거 기록, 리스크 수용 결정 필요.
- Real-ESRGAN 가중치 별도 라이선스 명시 부재 → 동일.
- 베이스 배경 제거/AI 슬로모의 실제 모델·품질 미확인 → 중복 구현 방지 위해 착수 시 코드 확인 필수.

---

## 배치 3: 트래킹·안정화

### 3.1 대상 30개 (REMOVED.md "2번" + Mocha Pro·3D Camera Tracker)

분류별:

| 분류 | 개수 | 대상 |
|---|---|---|
| 포인트/코너핀 트래킹 | 5 | Corner Pin Tracker, King Pin Tracker, Spot Clone Tracker, TrackX, SliceX |
| 플래너/서피스/마스크 트래킹 | 6 | Mocha Pro, Mocha VR, Resolve Surface Tracker, Resolve Tracker, DriveX, Lockdown |
| 카메라 솔브 | 3 | 3D Camera Tracker, CameraTracker(Foundry), SynthEyes |
| 얼굴/지오 트래킹 | 2 | FaceTracker(KeenTools), GeoTracker(KeenTools) |
| 안정화 | 10 | BCC Optical Stabilizer, Warp Stabilizer, Stabilizer(NewBlue), Resolve Stabilizer, BCC Stabilize(Premiere), Mercalli, F_Steadiness, SteadyMove, Lock & Load X, Lock & Load |
| 매치무브 | 1 | Resolve Match Move |
| 도구/임포트 | 3 | MochaImport+, Tracker Tools, Fast Tracker |

합계 30개. 경계 사례로 유지 중인
BCC Match Move, BCC Corner Pin Studio, CornerPinner, Silhouette,
FaceBuilder는 이 배치에서 연동 혜택을 같이 받는다.

판정: 30개 전부가 "트래커를 새로 구현"할 대상이 아니다. 베이스에
모션/얼굴/오브젝트 트래킹이 있으므로, 재도입의 본체는
**트래킹 결과를 키프레임/널 레이어/카메라로 내보내는 워크플로**와
각 원본의 컨트롤 표면(분석 영역, 코너핀 적용, 안정화 강도/크롭 등)이다.
카메라 솔브 3개와 GeoTracker(메시 기반)는 베이스 트래커로 대체가
어려운 고급 기능이라 후순위/부분 구현으로 분리한다.

### 3.2 자체 트래커 연동 설계

핵심 인터페이스 — 트래킹 실행 결과를 이펙트와 분리된 데이터로 둔다:

```
TrackSession {
  id, sourceLayerId, range: [inFrame, outFrame], method:
    point | planar | cornerPin | face | object | cameraSolve | stabilize
  seed: { points[] | quad | maskRef | faceIndex }
  options: { searchRadius, subpixel, occlusionHandling, ... }
}
TrackResult {
  sessionId, frames: [{
    frame, confidence,
    point?: vec2, corners?: [vec2 x4],          // 포인트/코너핀
    transform?: { position, scale, rotation },  // 플래너/안정화
    camera?: { position, rotation, focal },     // 솔브
    maskRef?: cacheKey                          // 마스크 트래킹
  }]
}
```

키프레임 내보내기 (사용자가 고르는 적용 방식 3종):
1. **베이크**: 결과를 대상 레이어/널 레이어의 위치·스케일·회전 또는
   코너핀 파라미터에 키프레임으로 기록. 이후 트래커와 무관하게 편집 가능.
   AE 워크플로와 동일해 튜토리얼 호환이 가장 좋다. 기본값으로 권장.
2. **라이브 링크**: 이펙트 파라미터가 TrackResult를 참조해 렌더 시점에
   값을 읽음. 재분석하면 자동 반영되지만 프로젝트 이식성/결정성이 떨어짐.
3. **카메라/널 생성**: 솔브 결과로 3D 카메라 레이어 + 포인트 널들을 생성.

좌표계 규칙 (버그가 가장 많이 나는 지점이라 먼저 고정):
- 트래킹 좌표는 소스 레이어 로컬 픽셀, 컴포지션 좌표 변환은 내보내기
  시점에 한 번만. 레이어 트랜스폼/부모 연결을 반영한 변환 행렬을 기록.
- 코너핀은 4점 순서(TL, TR, BR, BL) 고정, 원본별 순서 차이는 어댑터에서 흡수.
- 안정화는 역변환 적용 + 크롭/스케일 자동 계산을 결과에 포함.

실행 모델: 분석은 비동기 작업(진행률, 취소, 구간 재분석), 결과는
프로젝트에 저장(재열람 시 재분석 없음). 신뢰도 낮은 프레임은 UI에
표시하고 수동 키프레임 보정 지점으로 쓴다.

안정화 전용: 베이스 트래커의 프레임 간 변환 추정 + 스무딩(경로 평활화)
+ 워프 적용으로 구성. Warp Stabilizer의 서브스페이스 워프급 품질은
1차 범위 밖으로 명시한다.

### 3.3 막힌 것

- 베이스 트래커의 실제 API/정확도 미확인 (착수 시 코드 확인이 첫 작업).
- 카메라 솔브(3D Camera Tracker, SynthEyes, CameraTracker)와
  GeoTracker는 베이스 기능으로 대체 불가 추정 → 자체 솔버는 별도
  대형 작업이라 배치 3 후반 또는 별도 배치로 분리 권장.
- Mocha Pro급 플래너+메시 워프는 베이스 플래너 품질 확인 후 범위 결정.

---

## 배치 4: 3D (shader3d 15개)

### 4.1 대상과 요구사항 표

constraint-inventory 기준 shader3d 15개 전수. 파라미터 라벨에서
카메라/라이트/모델/깊이 관련 컨트롤을 확인해 요구사항을 판정했다.

| 이펙트 | 패스 | 레이어입력 | glTF 임포트 | 라이트 연동 | 카메라 연동 | 깊이 입력/출력 | 비고 |
|---|---|---|---|---|---|---|---|
| Element (Video Copilot) | 12 | 4 | **필수** | 필수 (키 라이트, 환경) | 필수 | 출력 권장 | Scene Setup/그룹/재질 구조. 배치 4의 본체 |
| FreeForm Pro (Mettle) | 4 | 7 | 불필요 (메시 변형) | 필수 (Key Light Layer follow) | 필수 (Object Null follow) | 깊이 맵 입력 | 레이어를 메시로 변형 |
| ShapeShifter AE (Mettle) | 4 | 5 | 불필요 (텍스트/마스크 돌출) | 필수 | 필수 | — | 베벨/돌출 |
| Flux (Mettle) | 3 | 5 | 불필요 | 필수 | 필수 (FOV/회전/줌 내장) | **깊이 입력 필수** (Depth Near/Far/Threshold) | 깊이 기반 파티클/변위. 배치 2 깊이 모델과 연결 |
| Fractal Noise 3D (Crossphere) | 2 | 4 | 불필요 (볼륨) | 내장 키 라이트 → 연동 가능 | 볼륨 회전 | — | 레이마칭 볼륨 |
| Power Sphere | 3 | 5 | 선택 (절차적 구 + OBJ 라벨 존재) | 필수 (Key/Fill, Environment Layer) | 필수 (Object Null) | DOF 내장 | 환경 레이어 입력 |
| Power Cylinder | 3 | 5 | 선택 | 필수 | 필수 | DOF 내장 | 〃 |
| Power Hyperboloid | 3 | 5 | 선택 | 필수 | 필수 | DOF 내장 | 〃 |
| Power Droste | 1 | 5 | 불필요 | 내장 | 회전 내장 | Depth Fog | 재귀 구조 |
| Crates 3D Displace | 1 | 3 | 불필요 | 내장 라이트 | **Use Comp Camera** 라벨 존재 | **깊이/하이트 맵 레이어 입력** | 배치 2 깊이와 연결 |
| Crates Aurora | 3 | 2 | 불필요 | — | Use Comp Camera | — | 볼륨 오로라 |
| Crates Black Hole | 3 | 2 | 불필요 | — | Use Comp Camera | — | 레이마칭 |
| Cubic Fractal | 3 | 2 | 불필요 | 내장 (림 라이트, 소프트 섀도) | Use Comp Camera | — | 프랙탈 레이마칭 |
| Camera3D Toolkit Pro Depth of Field | 2 | 3 | 불필요 | — | 카메라 거리 연동 | **깊이 입력 필수** | DOF. 깊이 소스 연결이 핵심 |
| Optical Flares (Video Copilot) | 2 | 4 | 불필요 | **Track Light** (라이트 레이어 추적) | 필수 | 오클루전 깊이 선택 | kind가 shader3d로 분류돼 있으나 실체는 배치 1 플레어. 배치 4에서는 라이트 추적 연동만 |

판정 요약:
- glTF 임포트가 진짜 필수인 것은 **Element 1개**뿐이다. Power 계열은
  절차적 도형이 본체이고 모델 교체는 확장이다. 따라서 glTF 파이프라인은
  Element 요구사항 기준으로 설계하면 과잉 투자를 피할 수 있다.
- 라이트/카메라 연동은 15개 중 12개가 요구한다. "Use Comp Camera",
  "Key Light Layer (follow)", "Object Null (follow)", "Track Light" 같은
  라벨이 이미 파라미터에 있어, 호스트가 컴포지션 카메라/라이트/널의
  트랜스폼을 uniform으로 공급하면 기존 컨트롤 표면을 그대로 살릴 수 있다.
- 깊이 입력은 Flux, Crates 3D Displace, Camera3D Toolkit DOF 3개가
  필수이고, 배치 2의 깊이 추정 모델 출력을 깊이 소스로 연결하면
  레이어 입력 없이도 동작하게 된다.

### 4.2 호스트 요구사항

1. **씬 패스 타입**: 패스 그래프에 3D 씬 패스(메시 목록, 재질, 라이트,
   카메라)를 선언하고 컬러+깊이+노멀을 출력. 이후 셰이더 패스가 합성.
   렌더러는 베이스의 기존 3D(카메라·라이트·모델) 위에 얹는 방향이
   1순위 — 별도 렌더러를 만들지 않는다.
2. **glTF 임포트**: glTF 2.0/GLB, PBR 재질(베이스컬러/메탈릭/러프니스/
   노멀/이미시브), 애니메이션 클립(후순위), 텍스처는 프로젝트 에셋으로
   복사+해시 캐시(DESIGN 2.5). USDZ는 iOS 네이티브 경로로 선택 지원.
3. **카메라/라이트/널 바인딩**: 레이어 참조 파라미터가 3D 카메라·라이트·
   널 레이어를 가리키면 트랜스폼(위치/회전/FOV, 라이트 색/강도/종류)을
   uniform으로 공급. 미연결 시 이펙트 내장 카메라/라이트 값 사용
   (기존 기본값 동작 유지).
4. **깊이 채널**: 씬 패스의 깊이 출력과 깊이 입력 레이어/모델 출력을
   같은 형식(R32F, 선형 거리, near/far 메타데이터)으로 통일.
   DOF/오클루전/뎁스 와이프가 같은 소스를 공유한다.
5. **그림자/환경**: 환경 레이어를 환경 맵으로 샘플링(Power 계열,
   Element), 그림자는 1차에서 섀도 맵 1장 수준으로 제한하고 명시.

### 4.3 막힌 것

- 베이스 3D 모델 렌더러의 재질/애니메이션 수준 미확인.
- Element의 그룹/파티클 복제(그룹별 복제·랜덤)는 씬 패스 위에
  인스턴싱 설계가 추가로 필요 — 배치 6(파티클/컴퓨트)과 경계 조정.
- Optical Flares의 shader3d 분류는 변환기 분류 문제로 보이며,
  배치 1에서 이미 다루므로 배치 4 대상에서 사실상 제외해도 된다(14개).

---

## 배치 5: 시간 방향 (히스토리 125개)

### 5.1 대상 요약

constraint-inventory에서 `uses: [history]` 125개. 패스 분포:
1패스 55, 2패스 20, 3패스 34, 4패스 8, 5패스 4, 6패스 2, 9패스 1,
32패스 1(Newton). 레이어 입력 보유 94개.
카테고리 상위: Sapphire 25, Continuum 20, RE:VisionFX 11, Ignite Pro 10,
Vimager 8, AE Native 7, Red Giant 6, Pixel Sorter Studio 6.

성격별 분류 (이름 기준 판정, 합계 125):

| 분류 | 대표 | 시간 접근 패턴 |
|---|---|---|
| 트레일/피드백 | Echo, S_Trails, BCC Trails, CC Time Blend, Motion Trails, S_Feedback 계열, Datamosh 계열, Pixel Mosh | 자기 출력 또는 입력의 frame(-1..-N) 누적 |
| 리타이밍/보간 | Timewarp, Twixtor, Kronos, BCC+ Retimer ML, SpeedX, Posterize Time, S_GetFrame, S_ReverseClip, Time Reverse | 임의 시간 오프셋, 앞 프레임(+1) 포함 |
| 시간 디노이즈/플리커 | DE:Noise, Denoiser, Neat Video Pro, BCC DeNoise/ML, S_Flicker 계열, DE:Flicker, Grain Removal | frame(-1), (+1) 양방향이 이상적 |
| 모션 블러/플로우 | Pixel Motion Blur, CC Force Motion Blur, ReelSmart Motion Blur, Camera-Shake Deblur, Motion Extractor | frame(-1)과 현재의 플로우 |
| 시간 변위 | Time Displacement, BCC Time Displacement, CC Wide Time, Slitscan, Time Bend | 픽셀별 시간 오프셋 (맵 기반) |
| 복원/수정 | BCC Frame Fixer ML, Dropout Fixer, Dust and Scratches, F_RigRemoval, RE:Fill, RE:Match | frame(-1)/(+1) 참조 |
| 상태 시뮬레이션 | Particular, Form, Tao, Plexus, Superluminal Stardust, Newton | 히스토리가 아니라 프레임 간 상태 버퍼 (배치 6 소관) |
| 기타 | Twitch, VHScam, CRT Emulator, Beauty 계열 시간 스무딩 등 | frame(-1) 단순 참조 |

중요한 판정: 125개 중 상태 시뮬레이션 6개(Particular/Form/Tao/Plexus/
Stardust/Newton)는 frame(-1) 재렌더로 풀리지 않는다. 배치 6(컴퓨트·
상태 버퍼)으로 넘기고, 배치 5 실질 대상은 **119개**다.
또한 피드백 계열(S_Feedback, Datamosh)은 "입력의 과거 프레임"이 아니라
"자기 출력의 과거 프레임"이라 캐시 의미론이 다르다(아래 5.2).

### 5.2 결정적 frame(-1) 재렌더 설계안 (호스트 캐시 확장)

현행(HOST_EXTENSION.md): 히스토리 이펙트는 "직전에 렌더된 입력"을 받는다.
순차 재생/내보내기에서는 맞지만 스크럽·역재생·건너뜀에서 어긋난다.

제안: 매니페스트 시간 접근 선언 + 결정적 재렌더 캐시.

1. **선언**: 이펙트 매니페스트에 `timeAccess: { input: [-2, +1],
   selfOutput: [-1] }` 식으로 필요한 오프셋 범위를 선언.
   기존 변환본은 history 사용 시 기본값 `input: [-1]`로 간주해 호환 유지.
2. **캐시 키**: (레이어 id, 이펙트 인덱스, 프레임 번호, 파라미터 해시,
   입력 소스 버전). 파라미터/입력 변경 시 해당 구간만 무효화.
   현행 캐시 키(레이어 id, 이펙트 인덱스)를 확장하는 형태다.
3. **결정적 재렌더**: frame t 렌더 시 필요한 frame t+k 입력이 캐시에
   없으면, 체인 앞부분(해당 이펙트 이전까지)을 시간 t+k로 재실행해
   채운다. 재귀 깊이는 선언 범위 합으로 제한하고, 순환(자기 출력
   피드백)은 아래 4번 규칙으로 끊는다.
4. **피드백 의미론**: selfOutput 참조는 "이전 프레임의 자기 출력"으로
   고정한다. 스크럽으로 임의 프레임에 점프하면 피드백 누적은
   레이어 시작 프레임부터 순차 재계산이 원칙이며, 비용이 크면
   키프레임 캐시(예: 30프레임 간격 체크포인트)에서 재개한다.
   체크포인트가 없으면 시작부터 — 이 비용을 UI에 표시한다.
5. **앞 프레임(+1)**: 리타이밍/디노이즈용. 소스 클립 범위 밖이면
   가장자리 프레임으로 클램프. 내보내기 시에는 룩어헤드 버퍼로
   순차 처리해 재렌더를 피한다.
6. **빠른 경로**: 순차 재생/내보내기에서는 현행 "직전 렌더" 캐시가
   그대로 히트하므로 성능 회귀가 없다. 재렌더는 스크럽/점프 시에만 발생.
7. **결정성 보장**: 같은 프레임·같은 파라미터면 스크럽 경로와 무관하게
   같은 결과. 난수 사용 이펙트는 시드를 프레임 번호에서 파생하도록
   변환 규칙에 명시(현행 셰이더의 time 기반 난수 점검 필요).

검증 방법(착수 시): 대표 이펙트(Echo, S_Trails, Twixtor, DE:Noise,
S_Feedback)를 순차 렌더와 스크럽 점프 렌더로 각각 뽑아 픽셀 일치 확인.
일치하지 않으면 캐시 키/무효화 버그로 판정한다.

### 5.3 막힌 것

- 피드백 계열의 체크포인트 간격·메모리 예산은 iPad 실측 후 결정.
- 시간 변위(픽셀별 오프셋)는 오프셋 범위가 맵 값에 따라 달라져
  선언 상한을 넉넉히 잡거나 프레임 범위 전체 캐시가 필요할 수 있다.
- 상태 시뮬레이션 6개는 배치 6 없이는 해결 불가 (범위 분리 명시).

---

## 권장 실행 순서

STATE의 배치 순서(2→3→4→5)를 기본으로 하되, 의존성 기준으로 조정안 제시:

1. **배치 5의 호스트 캐시 확장 먼저 (부분 선행)**: 결정적 frame(-1)은
   배치 2의 시간 모델(RIFE, 비디오 디노이즈)과 배치 3의 마스크 전파가
   모두 의존하는 기반이다. 이펙트 119개 전환은 뒤로 미루더라도
   캐시/선언 인터페이스는 먼저 고정하는 것이 좋다.
2. **배치 2 AI**: 모델 6종(깊이 Small, Real-ESRGAN, NAFNet, RIFE,
   MODNet/U²-Net, MediaPipe 얼굴) 연결로 재도입 9개 + 전환 37개가
   한 번에 열린다. 셰이더로 충분한 Topaz 10개는 배치 10으로 분리.
   GFPGAN 보류, LaMa/Real-ESRGAN 가중치 라이선스 기록 조건.
3. **배치 3 트래킹**: 베이스 트래커 API 확인 → TrackResult/키프레임
   베이크 인터페이스 → 포인트/코너핀/안정화 순. 카메라 솔브와
   GeoTracker는 분리해 후순위.
4. **배치 4 3D**: 카메라/라이트/널 바인딩(12개 공통) → 깊이 채널
   통일(배치 2 깊이 모델 재사용) → Element용 glTF 씬 패스.
   Optical Flares는 배치 1 소관으로 제외(실질 14개).
5. **배치 5 나머지**: 119개 선언 마이그레이션 + 결정성 검증 스윕.

공통 선행 확인 (어느 배치든 착수 첫 작업):
- AbsentMotion 베이스의 트래킹/배경 제거/AI 슬로모/3D 모델 모듈
  실제 API와 품질 확인. 설계 문서 기록만으로 중복 구현을 피할 수 없다.
- True Motion 소스는 링크 대기 중이라 병합하지 않는다(TRUE_MOTION.md).
  기능 체크리스트는 자체 구현 범위 판단에만 쓴다.

## 막힌 것 총괄

| 항목 | 영향 배치 | 해소 조건 |
|---|---|---|
| 베이스 기능(트래커/AI/3D) 실제 API·품질 미확인 | 2, 3, 4 | 착수 시 코드 확인 |
| GFPGAN 구성요소 라이선스 혼재 | 2 (얼굴 복원) | 보류 또는 법률 검토 |
| LaMa·Real-ESRGAN 가중치 라이선스 명시 부재 | 2 | NOTICE 근거 기록 + 리스크 수용 결정 |
| Depth Anything V2 Base/Large CC-BY-NC | 2 | Small만 사용 |
| 카메라 솔브·GeoTracker 대체 불가 | 3 | 별도 대형 작업으로 분리 |
| Element 인스턴싱 설계 | 4 (배치 6 경계) | 씬 패스 설계 시 결정 |
| 피드백 체크포인트 메모리 예산 | 5 | iPad 실측 |
| True Motion 소스 접근 불가 | 전체 | 사용자 링크 대기, 병합 금지 유지 |
