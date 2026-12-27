# 배치 3(트래킹)·4(3D) 인터페이스

작성: 2026-12-27. STATE.md 수정·푸시·설치·Drive 동기화 없음.
AbsentMotion v5.7.1(Apache-2.0) 베이스 코드 확인 후 구현했다.
변경 파일마다 Apache-2.0 고지·변경 표시(Modified/Added 2026-12-27)를 넣었다.

산출물:

- `editor/host/patches/0005-tracking.patch` — TrackSession/TrackData
  스키마 + 키프레임 베이크(Kotlin), 신뢰도 노출, CI용 단위 테스트
- `editor/host/patches/0006-scene-binding.patch` — 카메라/라이트/널
  바인딩 uniform + 깊이 채널(C++ `scene_binding.h`, Kotlin 메타데이터)
- `editor/tools/convert.py` — shader3d 스텁을 씬 바인딩 uniform 기반
  구현으로 교체, `x-compat.sceneBindings` 메타데이터, shader3d 15개
  재변환해 `editor/converted/`에 반영(파라미터 ID/순서 동일 확인)
- `editor/tools/host_graph_check.mjs` — 오프라인 렌더에 씬 바인딩
  기본값 채움 + probe 시 슬롯/라이트 연결
- `editor/tools/track_bake_check.py` — 합성 트랙 수치 검증

패치 적용 순서 검증: 깨끗한 v5.7.1(필요 경로만 추출)에
0001→0002→0003(배치 5)→0004(배치 2)→0005→0006 순서로 전부 적용 성공
(0006은 0003/0004 위에 리베이스한 버전).

---

## 1. 베이스 API 확인 결과 (코드 기준)

설계 문서 기록과 달랐던 점이 핵심이다. 베이스는 이미 상당 부분을 갖고 있다.

### 트래킹

| 모듈 | 실제 API | 비고 |
|---|---|---|
| `shared/cpp/tracker/tracker.h` | `motion::Tracker(points[1..4], Options{patch 16, search 64, pyramid 4, minConfidence 0.60})`, `track(luma Frame) -> Result{points[4]{pos,confidence,lost}, transform, motion, lost}` | 패치 정합+유사 변환 피팅. 4점까지 네이티브 지원 |
| `media/MotionTracker.kt` | `PointTracker.track(LumaFrame): TrackResult(points, lost)` | **신뢰도가 JNI에서 올라오는데 Kotlin에서 버려지고 있었다** → 0005에서 노출 |
| `editor/MotionTrack.kt` | `trackFrames()` 비동기 분석, `motionOf()` 유사 변환, `Scene.withTrack()` 위치/회전/스케일 키프레임 베이크(단순화·부모 분해 포함), `trackNull()` 널 생성 | 포인트 베이크 워크플로 이미 존재. UI 시드는 1~2점만 |
| `editor/ObjectTrack.kt` + `media/ObjectTracker.kt` | NanoTrack 계열 박스 트래커, 앞뒤 방향, lost 판정 | 오브젝트 트래킹 존재 |
| `editor/FaceTrack.kt` | 얼굴 검출+매칭, `facepath` XML 저장, 가우시안 스무딩 | 얼굴 트래킹 존재 |
| `editor/Stabilize.kt` + `media/GlobalMotion.kt` | LK 코너+강체 피팅으로 카메라 경로 추정, 스무딩, 역변환+커버 줌, `stabpath` XML 저장, `absent.stabilizer` 이펙트(Off/Low/Med/High) | 안정화 이미 존재. 서브스페이스 워프는 없음 |
| 없는 것 | 코너핀(4점 호모그래피) 베이크, 플래너/마스크 트래킹, 카메라 솔브, GeoTracker(메시), 트랙 결과의 범용 저장 스키마, 신뢰도 UI | 이번 배치에서 스키마+베이크를 채움 |

### 3D

| 모듈 | 실제 API | 비고 |
|---|---|---|
| `shared/cpp/camera.cpp` | 카메라 레이어(kind=camera, fov Anim, 기본 60°), `ActiveCamera`, `EffectivePlacement`, `SceneLights`(최대 4, ambient/directional/point, 색/강도/폴오프), `Illuminate` | 좌표계: x 우, y 하, **z는 뷰어 반대 방향**(eye z=-focal) |
| `scene.h` | `Layer.kind`: camera/light/nullobj/model 등, `Placement{location,pivot,scale,rotation,z,tilt,space,turn}`, `Light{type,position,direction,color,intensity,falloff}` | 널/라이트/카메라 레이어 실재 |
| `media/Models.kt` | `GltfReader`(glTF/GLB), `ObjReader`: 위치/노멀/UV/버텍스 컬러, 재질 슬롯+텍스처, 스키닝. 삼각형 예산 50k(고품질 100k) | **glTF 임포트는 이미 있다** |
| `shared/cpp/model.cpp` | `DrawModel` CPU 삼각형 래스터라이저, 버텍스 컬러 셰이딩, 스키닝 포즈 | PBR 없음, 깊이/노멀 출력 버퍼 없음, 씬 패스로 샘플링 불가 |
| `depth.h` | 페인터 알고리즘용 평면 컷/정렬 | 깊이 텍스처 채널 아님 |
| 변환본 shader3d | `aurea_layer_valid/position/axis`, `aurea_camera_*`, `aurea_ray`, `aurea_depth`가 전부 스텁(항상 invalid/상수) | 이번 배치에서 uniform 기반으로 교체 |

좌표계 규칙(0006에서 고정): 셰이더 월드 = 컴포지션 픽셀, 원점 좌상단,
+x 우, +y 하, **+z 뷰어 방향**(원본 플러그인 스텁의 카메라 z=+1000,
forward -z와 일치). 엔진 z와 부호가 반대라 경계에서 한 번만 뒤집는다.

---

## 2. 배치 3: 트래킹

### 스키마와 베이크 (`TrackBake.kt`, 0005)

- `TrackSession{id, sourceLayerId, method, in/outFrame, mediaW/H,
  seedPoints, options{patch/search radius, minConfidence, smoothing}}`
  method: Point/CornerPin/Planar/Face/Object/Stabilize/CameraSolve/GeoTracker
- `TrackData`(TrackResult 스키마; `media.TrackResult`와 이름 충돌이라
  개명) `{session, samples[{frame, confidence, points, size, rotation,
  lost, maskRef}]}` + `trackdata` XML 노드 직렬화/역직렬화(프로젝트 저장,
  재열람 시 재분석 없음)
- 좌표 규칙: 샘플은 소스 미디어 픽셀(좌상단 원점), 코너 순서
  TL,TR,BR,BL 고정, 컴포지션 변환은 베이크 시점에 한 번만
  (`Scene.videoToScene` Affine 주입)
- `repaired()`: lost/저신뢰 프레임은 양쪽 정상 프레임 사이 선형 보간,
  양끝 불량 프레임은 버림(없는 움직임 발명 금지)
- 포인트/얼굴/오브젝트/플래너: `similarityMotion()` 최소자승 유사 변환
  (4점에서도 동작; 기존 `Sim.between`은 2점만 사용) → 기존
  `Scene.withTrack()` 베이크 재사용
- 코너핀: `cornerPinCorners()` + `Scene.withCornerPinTrack()`가 원본
  포인트 프로퍼티 4개(예: BCC Corner Pin Studio
  pinUpperLeft/UpperRight/LowerRight/LowerLeft, S_WarpCornerPin
  cornerTL/TR/BR/BL)에 키프레임 기록, 구간 밖 기존 키 보존.
  `homography()` DLT 행렬도 제공(메시 워프 소비자용)
- 플래너: `planarAffines()` 최소자승 아핀(시어 포함)
- 안정화: `stabilizePath()` 스무딩→역변환→커버 줌을 기존
  `absent.stabilizer`가 소비하는 `t,dx,dy,degrees` 경로 형식으로 출력
  (렌더 경로 공유)
- 적용 방식: Bake 구현. LiveLink(렌더 시 트랙 참조)와
  CreateCamera(솔브→카메라/널 생성)는 enum에 예약만 하고 미구현 명시
- 신뢰도: `media.TrackResult.confidences`, `TrackStep.confidence` 노출

### 재도입 30개 분류별 적용 경로

경로 코드: **A** 베이스 트래커+이번 베이크로 바로 가능(컨트롤 표면만),
**B** 베이스 기능 있으나 UI/컨트롤 표면 작업 필요,
**C** 후순위 분리(솔버/메시), **D** 임포트/도구 성격.

| 분류 | 대상 | 경로 | 근거 |
|---|---|---|---|
| 포인트/코너핀 5 | Corner Pin Tracker, King Pin Tracker | A | 4점 네이티브 트래커 + 코너핀 베이크 |
| | TrackX, SliceX | A/B | 포인트 베이크 + 마스크 연동 UI |
| | Spot Clone Tracker | B | 포인트 베이크 + 클론 스탬프 오프셋 컨트롤 |
| 플래너/서피스/마스크 6 | Resolve Tracker, DriveX | B | 포인트/아핀 베이크는 가능, 플래너 표면 피팅은 코너 4점 근사 |
| | Mocha Pro, Mocha VR, Resolve Surface Tracker, Lockdown | B/C | 진짜 플래너+메시 워프는 베이스에 없음. 4점 아핀/호모그래피 근사로 시작, 메시 워프는 별도 |
| 카메라 솔브 3 | 3D Camera Tracker, CameraTracker, SynthEyes | **C 후순위** | 베이스에 솔버 없음. 자체 솔버는 별도 대형 작업 |
| 얼굴/지오 2 | FaceTracker | B | 베이스 얼굴 트래킹 + 베이크, 랜드마크 수준은 아님 |
| | GeoTracker | **C 후순위** | 메시 기반, 대체 불가 |
| 안정화 10 | Warp Stabilizer, BCC Optical Stabilizer, Stabilizer(NewBlue), Resolve Stabilizer, BCC Stabilize(Premiere), Mercalli, F_Steadiness, SteadyMove, Lock & Load X, Lock & Load | A | 베이스 안정화 경로 공유, 강도/크롭 컨트롤 표면 차이만. Warp급 서브스페이스 워프는 범위 밖 명시 |
| 매치무브 1 | Resolve Match Move | A | 포인트/코너 베이크 |
| 도구/임포트 3 | MochaImport+ | D | 외부 트랙 데이터 임포트 → TrackData로 변환하면 베이크 공유 |
| | Tracker Tools, Fast Tracker | D/B | 베이크 결과 편집 도구 성격 |

경계 유지분(BCC Match Move, BCC Corner Pin Studio, CornerPinner,
Silhouette, FaceBuilder)도 같은 베이크를 받는다. 특히 BCC Corner Pin
Studio/S_WarpCornerPin은 코너핀 베이크 대상 프로퍼티가 실재함을 확인했다.

---

## 3. 배치 4: 3D

### 씬 바인딩 uniform 인터페이스 (0006, `scene_binding.h`)

호스트가 compat 셰이더 선언 시 이름으로 채운다(파라미터 아님, 예약 이름):

```
float3 aurea_scene_camera_pos/right/down/forward   // 셰이더 월드
float  aurea_scene_camera_fov (rad), _focal (px), _valid_f
float  aurea_scene_light_count_f                   // 0..4
float4 aurea_scene_light_pos[4]    // xyz + type(0 ambient/1 dir/2 point)
float4 aurea_scene_light_dir[4]    // xyz + intensity
float4 aurea_scene_light_color[4]  // rgb + falloff
float4 aurea_scene_layer_pos[8]    // xyz + valid; 슬롯=layer 파라미터 순서
float3 aurea_scene_layer_axis0/1/2[8]
float4 aurea_scene_layer_misc[8]   // kind, fov rad, intensity, falloff
float4 aurea_scene_layer_color[8]  // rgb + opacity
shader aurea_depth_map; float aurea_depth_near/far/valid_f
```

- layer 파라미터의 int uniform 자체가 슬롯 인덱스를 운반하므로
  `aurea_layer_valid(centerNull)` 호출이 그대로 동작한다. SkSL uniform
  배열은 상수 인덱스만 허용(실측: "index expression must be constant")
  이라 변환기가 리터럴 인덱스 if-체인 헬퍼(`*_at(int)`)를 생성한다.
- 카메라 레이어가 없으면 엔진 기본 뷰(중심 눈, fov 60°)를 공급하고
  `_valid_f=0`. 라이트는 엔진 `SceneLights` 최대 4개.
- 슬롯의 선택 레이어는 최상위/형제 레이어에서 찾는다(중첩 그룹 내부
  레이어는 미해결 → valid=0; 한계로 명시).

### 깊이 채널 형식

- 형식 계약: **R32F, 카메라 평면으로부터의 선형 거리(컴포지션 픽셀)**,
  near/far 메타데이터 uniform, 무효/하늘은 셰이더 공간에서 `>=1e19`
  (변환본이 이미 검사하는 규약), `aurea_depth_valid_f`로 유효성 표시.
- 현재 생산자: 선택한 깊이 레이어 이미지를 바인딩하고 `.r`을
  [near,far] 정규화 깊이로 해석(alpha<0.5 무효). 즉 지금 정밀도는
  생산자 이미지 수준이며 진짜 float32가 아니다. 네이티브 R32F
  생산자(씬 패스/배치 2 ML 깊이)는 같은 자식 이름에 꽂히면 셰이더
  변경 없이 동작한다.
- sceneDepth 선언 이펙트는 2개(Fractal Noise 3D, Camera3D Toolkit DOF)
  뿐이고 둘 다 깊이 레이어 파라미터가 없어 기본은 무효(하늘) 처리된다.
  Flux의 Depth Near/Far(m 단위)는 자체 파라미터로 별개다.

### shader3d 15개 메타데이터 매핑

next-batches의 "12개"를 실제 파라미터로 재계수하면 직접 바인딩
14개(슬롯 10 + Use Comp Camera 4) + Element(내장 키 라이트)다.

| 이펙트 | 슬롯(slot: param, accept) | 카메라 | 라이트 | 깊이 |
|---|---|---|---|---|
| Fractal Noise 3D | 0: centerNull (null) | uniform | 배열 | **sceneDepth 선언** |
| Power Sphere/Cylinder/Hyperboloid | 0: centerNull (null), 1: lightLayer (light/null) | uniform | 슬롯+배열 | DOF 내장 |
| Power Droste | 0: centerNull (null) | uniform | 내장 | Depth Fog 내장 |
| Flux | 0: centerNull (null), 1: lightLayer (light/null) | 내장 FOV/회전 + uniform | 슬롯+배열 | Depth Near/Far 자체 파라미터 |
| FreeForm Pro | 0: centerNull, 1: lightLayer | uniform | 슬롯+배열 | 변위 맵 레이어 |
| ShapeShifter AE | 0: centerNull, 1: lightLayer | uniform | 슬롯+배열 | — |
| Camera3D Toolkit DOF | 0: focusLayer (null/any) | uniform | — | **sceneDepth 선언** |
| Optical Flares | 0: lightLayer Track Light (light/null) | uniform | 슬롯 | 오클루전 레이어 |
| Crates 3D Displace | — (mapLayer 깊이/하이트 레이어 이미지) | Use Comp Camera | 내장 | 맵 레이어 |
| Crates Aurora / Black Hole / Cubic Fractal | — | Use Comp Camera | 내장(일부) | — |
| Element | — (envLayer 환경 레이어 이미지) | uniform | 내장 키 라이트 + 배열 가능 | 출력 권장(씬 패스) |

변환기 메타데이터: `x-compat.sceneBindings[{slot,param,label,accept}]`,
`sceneDepth/depthInput/depthNear/depthFar`. 호스트 슬롯 순서 =
`layerInputs` 중 layer 종류의 순서로 양쪽이 일치한다.

### Element glTF 씬 패스: 설계+인터페이스까지

- 베이스에 glTF 임포트와 모델 레이어 렌더가 이미 있으나, 이펙트 패스
  그래프가 샘플링할 수 있는 씬 패스(컬러+깊이+노멀 출력)는 없다.
  `scene_binding.h`에 `ScenePass/ScenePassMesh` 계약만 고정했다:
  모델 URI, 그룹, 변환 행렬, 재질 슬롯, 인스턴스 수, 깊이/노멀 출력
  플래그, near/far. 카메라/라이트는 Binding에서 온다.
- 실제 렌더러 추출(CPU 래스터라이저를 패스로 분리, PBR, 그림자,
  그룹 복제 인스턴싱)은 이번 배치에서 구현하지 않았다. 한계:
  Element는 여전히 절차적 셰이더 경로로 동작하고, glTF 모델 교체는
  모델 레이어를 따로 얹는 방식만 가능하다.

---

## 4. 검증

| 항목 | 결과 |
|---|---|
| 트래킹 수치 (`track_bake_check.py`, 합성 데이터) | 14/14 PASS. 유사 변환 회전 30.000000°/스케일 1.5, 재투영 오차 5.9e-14px, 노이즈에서 LSQ RMS 0.746 < 2점 1.569, 보간 (10,5) 정확, 호모그래피 재투영 3.2e-14px, 안정화 잔차 9e-19·줌 1.0492 |
| Kotlin 단위 테스트 | `TrackBakeTest.kt`를 패치에 포함(CI용). **로컬 Kotlin 툴체인 없음 → 컴파일/실행 미검증** |
| C++ 헤더 | `scene_binding.h` g++ 단독 컴파일+좌표 변환 assert 통과. effects.cpp 전체 컴파일은 Skia 헤더 필요 → **미검증(CI)** |
| SkSL 컴파일 | 재변환 shader3d 15개 **49/49 패스 통과** (CanvasKit) |
| 오프라인 렌더 | 아래 참조 |
| 패치 적용 | 0001→0002→0004→0005→0006 순서 적용 성공 |
| 디바이스 렌더 | 미실행 |

### 오프라인 렌더

`host_graph_check.mjs`(CanvasKit, 씬 바인딩 기본 카메라 채움)로 직접
이미지를 열어 확인했다. 증거 PNG: `editor/render/scene-binding/`.

- Power Sphere / Fractal Noise 3D / Power Cylinder / Droste /
  Hyperboloid (320x180): 렌더 성공, NaN 없음. Power Sphere는 기본
  반경 340px라 테스트 해상도에서 화면을 가득 채우는 어두운 구로
  보인다(1080p 기준 기본값이라 테스트 크기 문제로 판단).
- Element (160x90): 음영 있는 3D 형상 렌더, meanLuma sunset 0.123,
  probe(env 레이어 연결) 0.232로 연결 경로 동작.
- Optical Flares (160x90): 코어+고스트 트레인 확인, black meanLuma
  0.0097/max 1.0, probe(Track Light 슬롯 연결) sunset 0.441→0.432로
  슬롯 follow 경로가 실제로 값을 바꿈을 확인.
- Flux / Camera3D DOF는 레이마칭 비용으로 시간 초과(280s) 안에
  끝나지 않아 렌더 미완. SkSL 컴파일은 15개 전부 통과했으므로
  컴파일 실패가 아니라 오프라인 렌더 속도 문제다.

---

## 5. 한계와 남은 것

- Kotlin/C++ 실제 컴파일은 CI 몫. 특히 `TrackBake.kt`의 Scene 확장
  함수들과 effects.cpp 채움 분기는 정적 검토만 했다.
- 트래킹 UI: 4점 시드 선택, 신뢰도 표시, 베이크 대상 선택 UI 없음.
  분석 실행 자체는 기존 `trackFrames` 재사용 전제.
- 플래너 메시 워프, 카메라 솔브, GeoTracker: 후순위 분리(위 표 C).
- LiveLink/CreateCamera: 예약만, 미구현.
- 깊이 생산자: 진짜 R32F 씬/ML 깊이 없음. 지금은 선택 레이어 이미지
  해석뿐이라 sceneDepth 2개는 기본 무효 상태.
- Element 씬 패스 렌더러 미구현(계약만). PBR/그림자/인스턴싱 없음.
- 중첩 그룹 내부 레이어 슬롯 미해결, 라이트 4개 상한(엔진 상한),
  슬롯 8개 상한.
