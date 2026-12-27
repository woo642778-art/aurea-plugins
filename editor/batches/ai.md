# 배치 2: AI 계열 (ML 패스 인터페이스 · 모델 매니페스트 · 재도입)

작성: 2026-12-27. 범위: `next-batches.md` 2장. STATE.md 수정, 푸시,
설치, Drive 동기화, 모델 가중치 다운로드는 하지 않았다. 수치 원본:
`editor/render/ai-results.json`, `editor/render/ai-sksl-check.json`,
렌더 이미지 `editor/render/ai/`.

**한 줄 요약**: 실추론은 아직 안 된다. ML 패스 선언·비동기 프레임 캐시·
타일링/해상도 정책·폴백까지를 호스트 패치 0004와 변환 메타데이터로
고정했고, 59개 이펙트(전환 37 + 재도입 22)에 모델 매핑을 붙였다.
백엔드가 없으면 기존 고전 CV 셰이더가 그대로 렌더된다(폴백이 정확히
기존 결과와 같음은 해시로 검증).

## 1. 베이스 실측 — 전제가 바뀌었다

next-batches의 첫 작업(베이스 AI 모듈 확인)을 AbsentMotion v5.7.1
소스에서 수행했다.

- 베이스에는 이미 ncnn AI 스택이 있다: `absent_ai` 라이브러리 +
  Kotlin `AiNative`(범용 `nativeForward`, 전용 upscale/interpolate/
  inpaint/cutout), iOS JNI 심 포함. 모델은 온디맨드 다운로드 +
  sha256 고정(`AiModels.kt`).
- 우리 후보 중 베이스가 이미 받는 것: RIFE 4.25/4.25-lite,
  Real-ESRGAN general-x4v3·x4plus 등, big-lama, MobileSAM.
  없는 것: 깊이, 얼굴 478 랜드마크, 인물 멀티클래스 분할, NAFNet류
  디노이즈/디블러. 자체 컷아웃(배경 제거)과 YuNet 얼굴 검출도 있다.
- **막힌 지점**: 이펙트 엔진 `amengine`(effects.cpp)은 ncnn과 링크되지
  않고, 패스 그래프 안에서 프레임 픽셀을 읽어 추론하는 경로가 없다.
  AI 도구들은 비트맵 단위 Kotlin 워크플로다. 그래서 이번 배치는
  인터페이스+폴백까지가 정직한 범위이고, 실추론은 (a) 프레임 리드백
  (b) ncnn 링크 또는 Kotlin 사전계산 백엔드 등록 (c) 셰이더가
  `<target>_available_f`를 보고 ML 출력을 실제로 샘플링하도록
  이펙트별 배선, 세 가지가 남았다.

## 2. ML 패스 인터페이스 (호스트 패치 0004)

`editor/host/patches/0004-ml-pass.patch` (0001→0002→0003→0004→0005
순서 적용 검증 완료; 0003/0005는 병행 배치 패치. 0006은 0004와
무관하게 적용 실패 상태라 해당 배치에서 확인할 것). Apache-2.0 고지와
변경 표시 주석 유지.

- **선언**: 변환본 `x-compat.ml.passes[]` → Kotlin `MlPass` 파싱·검증
  → runtimeXml `<mlpass>` → C++ `Definition.mlPasses`. 필드: target
  (셰이더가 샘플링할 버퍼명), model(매니페스트 id), task, inputs
  (모델 입력→그래프 소스 매핑), outputs(kind: texture/mask/
  landmarks; 랜드마크는 32×16 RG 정규화 xy 텍스처 인코딩),
  resolution(프리뷰/내보내기 상한, 배수, 고정 크기), tiling
  (tile/overlap), cache.keyParams.
- **폴백 계약**: 셰이더는 `<target>_available_f`가 1일 때만 ML 출력을
  쓰고 0이면 고전 경로를 유지해야 한다. 캐시 미스/백엔드 없음이면
  호스트가 투명 blank + available_f=0을 바인딩하므로 폴백 결과는
  기존 렌더와 동일하다. 현재 59개 셰이더는 아직 ML 출력을 샘플링하지
  않으므로(배선은 실추론 단계 작업) 폴백이 곧 현행 동작이다.
- **비동기+프레임 캐시**: 캐시 키 = (레이어 id, 이펙트 인덱스, target,
  model, 프레임 시간(ms), 계획 입력 크기, keyParams 값). 스크럽 중
  미스는 블로킹하지 않고 워커 스레드로 큐잉, 완료 후 다음 렌더부터
  히트. 캐시 상한 128(초과 시 전체 비움, 히스토리 캐시와 같은 방식),
  `forgetHeld()`가 무효화 지점. 입력 콘텐츠 해시는 리드백이 생길 때
  키에 추가해야 한다(같은 프레임에서 소스 클립이 바뀌면 stale 가능 —
  한계로 명시).
- **타일링/해상도 정책**: `PlanMl` 순수 함수. 고정 크기 모델은
  레터박스 크기, 상한 모델은 프리뷰/내보내기 상한으로 긴 변
  다운스케일 후 모델 배수로 내림, 타일링 모델은 (tile−overlap) 간격
  타일 rect 목록을 백엔드에 전달(겹침 블렌딩은 백엔드 몫). 깊이/
  플로우는 타일링 없이 상한만. 추출 단독 컴파일 테스트로 확인:
  깊이 1920×1080 → 프리뷰 518×280, 내보내기 1036×574; 업스케일
  타일 256/겹침 10 → 40타일; NAFNet 프리뷰 1280×720 → 6타일.
- **백엔드 훅**: `EffectRuntime::setMlBackend(MlBackend)` /
  `setMlExportQuality(bool)`. `MlRequest`에 패스 선언·캐시 키·계획
  크기·타일·keyParams 값·rgba 스냅샷 필드(리드백 전까지 비어 있음)가
  실린다. 기본값은 백엔드 없음 = 전 프레임 폴백.
- 참고: 0001의 `staged()` 헤더 선언에 externals 파라미터가 빠져 있던
  것은 병행 배치 0003이 이미 고쳤고, 0004는 그 위에 리베이스했다.
- 검증 한계: Kotlin/C++ 컴파일·디바이스 렌더 없음(로컬 툴체인 부재).
  패치 적용 순서와 diff 검토, 플래너 단독 테스트까지가 검증 범위다.

## 3. 모델 매니페스트

`editor/models/models.json` + `editor/models/MODELS.md`. 라이선스 확인
후보 12개만 포함: Depth Anything V2 **Small**(Apache-2.0; Base/Large/
Giant CC-BY-NC 금지), Real-ESRGAN x4plus/general-x4v3(BSD-3),
NAFNet 디노이즈/디블러(MIT), Practical-RIFE 4.25(MIT), MODNet
(Apache-2.0), U²-Net(Apache-2.0), MediaPipe 얼굴 랜드마크/셀피
멀티클래스(Apache-2.0), MobileSAM(Apache-2.0), LaMa big-lama
(Apache-2.0). 베이스가 이미 다운로드하는 모델은 `baseModel`로 표시해
재사용 경로를 남겼다.

리스크 기록: **GFPGAN 보류**(StyleGAN2 비상용·DFDNet/FFHQ
CC BY-NC-SA 혼재 → Photo AI 얼굴 복원 제외), **LaMa·Real-ESRGAN
가중치 라이선스 명시 부재**(저장소 라이선스와 유지보수자 답변 근거,
NOTICE 기록 + 수용 결정 필요; 베이스도 같은 모델을 같은 표기로 받음).
가중치는 다운로드하지 않았다.

## 4. 이펙트별 모델 매핑 (59개)

매핑 원본은 `editor/tools/ml_mapping.py` 하나다. 변환기
(`tools/convert.py`)가 변환 시 메타데이터를 붙이고,
`tools/apply_ml_metadata.py`가 기존 변환본 37개에 붙이고 재도입
22개를 변환해 넣는다. ID/파라미터 순서/enum/프리셋/패스 셰이더는
해시로 불변 검증했다(37개 전부 변경 없음).

합계: ML 패스 보유 46개 이펙트·60개 패스, 셰이더만 13개
(Topaz 10 + ContrastUp/ColorX/StyleX — 라이선스 확인된 톤/스타일
모델이 없어 정직하게 모델 없음으로 표기).

| 이펙트 | id | 그룹 | ML 패스 ← 모델 |
|---|---|---|---|
| BCC+ Depth Map ML | `community.borisfx-continuum.depth-map-ml` | depth | mlDepth←depth-anything-v2-small |
| BCC+ Depth Wipe ML | `community.borisfx-continuum.bcc-plus-depth-wipe-ml` | depth | mlDepth←depth-anything-v2-small |
| AI Depth of Field | `community.baskl.ai-depth-of-field` | depth | mlDepth←depth-anything-v2-small |
| Depth Scanner | `community.blace-plugins.depth-scanner` | depth | mlDepth←depth-anything-v2-small |
| Resolve Depth Map | `community.premiere-resolve.resolve-depth-map` | depth | mlDepth←depth-anything-v2-small |
| AI Relight | `community.baskl.ai-relight` | depth | mlDepth←depth-anything-v2-small |
| Resolve Relight | `community.premiere-resolve.resolve-relight` | depth | mlDepth←depth-anything-v2-small |
| BCC+ Face ML | `community.borisfx-continuum.face-ml` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Resolve Face Refinement | `community.premiere-resolve.resolve-face-refinement` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| FacePro | `community.vimager.facepro` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| BCC+ Beauty Studio | `community.borisfx-continuum.beauty-studio-plus` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| BCC+ Skin Tone | `community.borisfx-continuum.skin-tone` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Pro Skin Retouch | `community.ignite-pro.pro-skin-retouch` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Skin Touch Up | `community.newblue.newblue-skin-touch-up` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Portraiture | `community.imagenomic.imagenomic-portraiture` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Beauty Box | `community.digital-anarchy.da-beauty-box` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Resolve Beauty | `community.premiere-resolve.resolve-beauty` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Resolve Ultra Beauty | `community.premiere-resolve.resolve-ultra-beauty` | face | mlFaceLandmarks←mediapipe-face-landmarker, mlFaceMask←mediapipe-selfie-multiclass |
| Face 3D | `community.nataworkstudio.face-3d` | face | mlFaceLandmarks←mediapipe-face-landmarker |
| BCC+ Matte Refine ML | `community.borisfx-continuum.matte-refine-ml` | matte | mlMatte←modnet |
| Quick Matte | `community.baskl.quick-matte` | matte | mlMatte←u2net |
| Resolve Object Removal | `community.premiere-resolve.resolve-object-removal` | matte | mlInpaint←lama-big |
| BCC+ DeNoise ML | `community.borisfx-continuum.denoise-ml` | restore | mlDenoised←nafnet-width32-denoise |
| ScaleUp | `community.vimager.scaleup` | restore | mlUpscaled←realesr-general-x4v3 |
| Crates Video Upscaler | `community.productioncrate.crates-video-upscaler` | restore | mlUpscaled←realesr-general-x4v3 |
| Detail-preserving Upscale | `community.ae-native.detail-preserving-upscale` | restore | mlUpscaled←realesrgan-x4plus |
| DeepClear | `community.vimager.deepclear` | restore | mlDenoised←nafnet-width32-denoise |
| ClearPlus | `community.vimager.clearplus` | restore | mlDenoised←nafnet-width32-denoise |
| Camera-Shake Deblur | `community.ae-native.camera-shake-deblur` | restore | mlDeblurred←nafnet-width32-deblur |
| ContrastUp | `community.vimager.contrastup` | restore | 셰이더만 (모델 없음) |
| ColorX | `community.vimager.colorx` | restore | 셰이더만 (모델 없음) |
| StyleX | `community.vimager.stylex` | restore | 셰이더만 (모델 없음) |
| BCC+ ReLight | `community.borisfx-continuum.relight` | relight | mlDepth←depth-anything-v2-small |
| ReLight | `community.tiffen.tiffen-relight` | relight | mlDepth←depth-anything-v2-small |
| Crates Height Relight | `community.lxfx.crates-height-relight` | relight | mlDepth←depth-anything-v2-small |
| Raytracing Relight | `community.raytracing-relight.raytracing-relight` | relight | mlDepth←depth-anything-v2-small |
| SpeedX | `community.vimager.speedx` | temporal | mlInterpolated←practical-rife-4.25 |
| Gigapixel AI | `community.topaz.topaz-gigapixel-ai` | reintroduce-ml | mlUpscaled←realesrgan-x4plus |
| Video AI | `community.topaz.topaz-video-ai` | reintroduce-ml | mlInterpolated←practical-rife-4.25, mlUpscaled←realesr-general-x4v3 |
| Video Enhance AI | `community.topaz.topaz-video-enhance-ai` | reintroduce-ml | mlDenoised←nafnet-width32-denoise, mlUpscaled←realesr-general-x4v3 |
| DeNoise AI | `community.topaz.topaz-denoise-ai` | reintroduce-ml | mlDenoised←nafnet-width32-denoise |
| Sharpen AI | `community.topaz.topaz-sharpen-ai` | reintroduce-ml | mlDeblurred←nafnet-width32-deblur |
| Photo AI | `community.topaz.topaz-photo-ai` | reintroduce-ml | mlDenoised←nafnet-width32-denoise, mlUpscaled←realesrgan-x4plus |
| JPEG to RAW AI | `community.topaz.topaz-jpeg-to-raw-ai` | reintroduce-ml | mlDenoised←nafnet-width32-denoise |
| Mask AI | `community.topaz.topaz-mask-ai` | reintroduce-ml | mlMatte←modnet |
| Topaz ReMask | `community.topaz.topaz-topaz-remask` | reintroduce-ml | mlMatte←modnet |
| Roto Brush | `community.extra-missing.roto-brush` | reintroduce-ml | mlMatte←mobilesam |
| Topaz Clean | `community.topaz.topaz-topaz-clean` | reintroduce-assist | mlDenoised←nafnet-width32-denoise |
| Adjust AI | `community.topaz.topaz-adjust-ai` | reintroduce-assist | mlDepth←depth-anything-v2-small |
| Topaz Adjust | `community.topaz.topaz-topaz-adjust` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz B&W Effects | `community.topaz.topaz-topaz-b-w-effects` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Clarity | `community.topaz.topaz-topaz-clarity` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Detail | `community.topaz.topaz-topaz-detail` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Glow | `community.topaz.topaz-topaz-glow` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Impression | `community.topaz.topaz-topaz-impression` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Lens Effects | `community.topaz.topaz-topaz-lens-effects` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Simplify | `community.topaz.topaz-topaz-simplify` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Star Effects | `community.topaz.topaz-topaz-star-effects` | reintroduce-shader | 셰이더만 (모델 없음) |
| Topaz Texture Effects | `community.topaz.topaz-topaz-texture-effects` | reintroduce-shader | 셰이더만 (모델 없음) |

판정 메모:
- 리라이트 계열은 깊이 모델 1개 + 셰이더에서 노멀 유도(별도 노멀
  모델 없음). 얼굴/뷰티 12개는 랜드마크+멀티클래스 마스크 2패스가
  공통 입력이라 모델 연결 1회로 다수가 열린다.
- SpeedX는 frame(+1)이 필요해 배치 5(결정적 시간 접근)에 의존한다.
  현재 선언은 history+current 형태만 고정했다.
- Roto Brush는 MobileSAM 프롬프트(브러시 스트로크=점 프롬프트)까지
  선언했고, 시간 전파와 스트로크 UI는 호스트 작업(배치 3/5 경계)이다.
- Resolve Object Removal의 마스크 입력(`objectMask`)은 이펙트 마스크
  컨트롤/호스트 프롬프트에서 공급되는 자리로 선언만 했다.

## 5. 재도입 22개와 Topaz 셰이더 10개 판정

- 제거된 소스 복원 가능: **가능함을 확인했다.** 제거 전 아카이브
  `source-archive/aurea-plugins-3181-mobile-removed.tar.xz.b64.part-*`
  (sha256이 README 기록과 일치)에서 Topaz 21 + Roto Brush 폴더가
  plugin.json+pass 셰이더 온전한 형태로 추출됐다.
- 재도입 경로: 에디터 카탈로그(`editor/converted/`)에 변환본 22개를
  넣고 index.json에 `reintroduced` 표시로 추가했다(변환본 2,535 →
  2,557개). **플러그인 소스 트리(claude-src/)는 복원하지 않았다** —
  AUREA 카탈로그로의 복귀는 별도 결정 사항이라 여기서 하지 않았다.
  복원 절차는 `apply_ml_metadata.py` 헤더에 기록했다.
- 셰이더로 충분한 Topaz 10개(Adjust, B&W, Clarity, Detail, Glow,
  Impression, Lens Effects, Simplify, Star Effects, Texture Effects):
  모델 없이 변환 셰이더로 재도입했고 `x-compat.ml.status =
  "shader-only"`로 명시했다. v2 품질 재작성은 배치 10 몫이다.
  설명문의 비제휴 문구는 원본에 이미 있었다.

## 6. 검증

- SkSL 컴파일: 메타데이터 붙은 59개 전부, 110/110 패스 통과
  (`render/ai-sksl-check.json`).
- 폴백 렌더: 대표 8개(Depth Map ML, Face ML, ScaleUp, SpeedX,
  Gigapixel AI, Roto Brush, Topaz Glow, Resolve Object Removal)를
  호스트 그래프 오프라인 실행(ml 타깃 blank + available_f=0)으로
  렌더, 8/8 ok, NaN 0. 이미지를 직접 확인했다: 깊이 맵 그레이,
  Gigapixel 노을 보존, Roto 매트 형태, Face ML 기본 뷰의 녹색 얼굴
  영역 표시(고전 흉내의 기존 동작). `render/ai/*.png`,
  `render/ai-results.json`.
- 자체 발견 결함 2건(기존 셰이더 문제, 이번 메타데이터와 무관 —
  셰이더 해시 불변으로 확인): SpeedX 가장자리 알파 0.38~0.42,
  Roto Brush 노을 장면 가장자리 알파 0.03(매트 기본값 성격일 수
  있으나 가장자리 구멍과 구분 필요). 배치 10/품질 패스에서 다룰 것.
- 패치 적용: 업스트림 v5.7.1 클론에 0001→0002→0003→0004→0005 순서
  적용 성공 (0006은 별도 실패, 위 참조).
  플래너 단독 테스트 통과(2장 수치).
- not-run: Kotlin/C++ 컴파일(CI 몫), 실추론(백엔드 없음), 디바이스
  렌더, 모델 다운로드/변환.

## 7. 남은 것 (실추론까지)

1. 프레임 리드백: 패스 그래프 입력(레이어/이전 타깃)을 계획 크기로
   래스터화해 `MlRequest.rgba`를 채우는 경로. 마진/좌표 정합 포함.
2. 백엔드 등록: ncnn을 amengine에 링크하거나 Kotlin `AiNative`로
   사전계산해 캐시에 넣는 브리지. 베이스 보유 모델(RIFE/Real-ESRGAN/
   LaMa/MobileSAM)부터 연결하면 재도입 9개 중 다수가 먼저 열린다.
3. 신규 모델 도입: Depth Anything V2 Small, NAFNet 2종, MediaPipe
   2종, MODNet/U²-Net(베이스 컷아웃과 품질 비교 후 택일). ncnn 변환
   스크립트 + 해시 핀 + NOTICE.
4. 셰이더 배선: 46개 이펙트가 available_f 게이트로 ML 출력을 실제로
   샘플링하도록 패스 수정(고전 경로 유지, 파라미터/프리셋 보존).
   깊이/얼굴 계열부터.
5. Roto Brush 스트로크 UI + 시간 전파, SpeedX frame(+1)(배치 5),
   Object Removal 마스크 공급 UI.
6. LaMa/Real-ESRGAN 가중치 라이선스 수용 결정, GFPGAN 법률 검토
   (또는 얼굴 복원 영구 제외 결정).
7. claude-src 소스 복원 여부 결정(에디터 카탈로그와 별개).
