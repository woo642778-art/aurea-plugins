# 모델 매니페스트 (배치 2: AI 계열)

작성: 2026-12-27. 기계 판독본은 같은 폴더 `models.json`이다. 이 문서는
라이선스 근거와 리스크 기록이 목적이며, **가중치는 다운로드하지 않았다.**
후보 선정 기준은 `editor/batches/next-batches.md` 2.2장(라이선스 문구를
확인한 후보만)이다.

## 베이스 실측 (2026-12-27, AbsentMotion v5.7.1 소스 확인)

next-batches의 "착수 시 베이스 AI 모듈 확인"을 수행한 결과, 베이스는 이미
ncnn 기반 AI 스택을 갖고 있다. 이게 배치 2의 전제를 바꾼다.

- 런타임: `absent_ai` 라이브러리(ncnn, Vulkan GPU/CPU) + Kotlin
  `AiNative` JNI. 범용 `nativeForward`(입력 텐서 목록 → 출력 텐서 목록),
  전용 `nativeUpscale`(타일 256, 겹침 10), `nativeInterpolate`(RIFE),
  `nativeInpaint`, `nativeCutout`가 있다. iOS도 JNI 심
  (`ios/native/am_ainativejni.h`)이 있어 같은 경로를 쓴다.
- 모델 배포: 동봉이 아니라 온디맨드 다운로드 + sha256 고정
  (`AiModels.kt`의 `AiModel` enum). 이미 받는 모델 중 우리 후보와
  겹치는 것: **RIFE 4.25/4.25-lite/4.26-large(MIT),
  Real-ESRGAN general-x4v3·wdn·animevideov3·x4plus·x4plus-anime(BSD-3),
  big-lama(Apache-2.0 표기), MobileSAM 인코더/디코더(Apache-2.0)**.
  그 외 자체 컷아웃(배경 제거, Apache-2.0), MI-GAN 512(MIT, 인페인팅
  경량), DeepFilterNet 계열(오디오), YuNet 얼굴 검출(동봉 ONNX, 박스+5점).
- **없는 것**: 깊이 추정, 얼굴 478 랜드마크, 인물 멀티클래스 분할,
  디노이즈/디블러 전용 모델(NAFNet류). 이 넷만 새로 들이면 된다.
- **연결이 안 된 것**: 이펙트 엔진 `amengine`(effects.cpp)은 ncnn과
  링크되지 않는다. AI 도구들은 비트맵 단위 Kotlin 워크플로(업스케일,
  오브젝트 제거, 슬로모, 배경 제거)이고, 이펙트 패스 그래프 안에서
  프레임 단위로 추론하는 경로는 없다. 그래서 배치 2의 호스트 작업은
  "모델을 새로 구하는 것"이 아니라 **ml 패스 인터페이스 + 비동기/캐시 +
  폴백**이며, 실추론 백엔드 연결(픽셀 리드백 + ncnn 링크 또는 Kotlin
  사전계산)은 그 다음 단계다. 패치 0004가 인터페이스를 고정한다.

## 후보 모델 (models.json과 동일)

| id | 기능 | 라이선스 | 베이스 보유 | 비고 |
|---|---|---|---|---|
| depth-anything-v2-small | 깊이 추정 | Apache-2.0 (**Small만**) | 없음 | Base/Large/Giant는 CC-BY-NC-4.0 사용 금지. 상대 깊이 |
| realesrgan-x4plus | 업스케일 x4 | BSD-3-Clause (저장소) | 있음 (DetailMax) | **가중치 라이선스 명시 부재 리스크** (아래) |
| realesr-general-x4v3 | 업스케일 x4 경량 | BSD-3-Clause (저장소) | 있음 (Detail, wdn 변형 Grain) | 동일 리스크 |
| nafnet-width32-denoise | 디노이즈 (SIDD) | MIT (코드·가중치) | 없음 | 입력 16 배수 제약은 타일링으로 흡수 |
| nafnet-width32-deblur | 디블러 (GoPro) | MIT (코드·가중치) | 없음 | 샤픈 계열도 이 모델+셰이더 후처리 |
| practical-rife-4.25 | 프레임 보간 | MIT (모델 링크 콘텐츠 포함 명시) | 있음 (SmoothMedium/Low) | SpeedX/Video AI. 베이스 AI 슬로모와 같은 모델 |
| modnet | 인물 매팅 | Apache-2.0 (코드·모델·데모) | 없음 (자체 컷아웃 있음) | 트리맵 없는 인물 전용. 컷아웃과 품질 비교 후 결정 |
| u2net | 범용 배경 제거/현저 객체 | Apache-2.0 | 없음 (자체 컷아웃 있음) | u2netp 경량 변형 포함. 동일 비교 필요 |
| mediapipe-face-landmarker | 얼굴 478 랜드마크 | Apache-2.0 (모델 카드) | 없음 (YuNet 검출만) | Apple Vision 대안 있음(iOS 한정, 동봉 불필요) |
| mediapipe-selfie-multiclass | 인물 멀티클래스 분할 | Apache-2.0 (모델 카드) | 없음 | 배경/머리/피부/얼굴피부/옷 클래스 |
| mobilesam | 프롬프트 세그멘테이션 | Apache-2.0 (코드·가중치) | 있음 (SplitParts) | Roto Brush 스트로크→마스크. 시간 전파는 자체 구현 |
| lama-big | 인페인팅/오브젝트 제거 | Apache-2.0 (저장소) | 있음 (RemoveStrong) | **가중치 라이선스 명시 부재 리스크** (아래) |

해상도 정책·타일링·입출력 형식의 수치는 `models.json` 각 항목에 있다.
요지: 프리뷰는 다운스케일 추론(모델별 상한), 내보내기는 풀 해상도
(타일링 모델은 타일 256~512 + 겹침 블렌딩, 고정 입력 모델은 레터박스,
깊이/플로우는 타일링 없이 상한 캡).

## 리스크 기록

1. **Real-ESRGAN 가중치**: 저장소 LICENSE는 BSD-3-Clause지만 릴리스
   자산인 가중치에 대한 별도 라이선스 명시가 없다. 베이스가 이미 같은
   모델을 BSD-3 표기로 다운로드하므로 실무 리스크는 베이스와 공유되지만,
   우리 이름으로 재배포/다운로드하기 전에 NOTICE에 근거를 기록하고
   리스크 수용 결정을 받아야 한다.
2. **LaMa (big-lama) 가중치**: 저장소는 Apache-2.0이나 가중치 별도
   라이선스 파일이 없고, 유지보수자 답변 기준 Apache-2.0이며 명시 요청
   이슈가 열려 있다. 베이스도 이미 같은 모델을 Apache-2.0 표기로 받는다.
   동일하게 NOTICE 기록 + 수용 결정 필요.
3. **GFPGAN 보류**: 본체는 Apache-2.0이나 LICENSE에 StyleGAN2(비상용)·
   DFDNet(CC BY-NC-SA) 제3자 구성요소가 명시돼 있고 학습 데이터 FFHQ도
   CC BY-NC-SA다. 법률 검토 전까지 얼굴 복원은 범위에서 제외한다.
   Photo AI는 업스케일/디노이즈 부분만 매핑하고 얼굴 복원은 비워 둔다.
4. **Depth Anything V2 변형 주의**: Small만 Apache-2.0. 변환/다운로드
   스크립트에서 변형명을 고정하고 해시를 핀으로 박아 실수로
   Base/Large를 받지 않게 한다.

## 제외 목록

- Robust Video Matting: GPL-3.0 계열이라 동봉 부적합.
- CodeFormer 등 S-Lab 라이선스 얼굴 복원: 비상용.
- BRIA RMBG 등 CC BY-NC 배경 제거: 비상용.
- SAM 2: Apache-2.0이나 크기·비디오 메모리 구조가 iPad 온디바이스에
  무겁다. MobileSAM+자체 시간 전파로 부족할 때만 재검토.
- Topaz/Boris FX 등 상용 벤더 가중치: 사용 금지. 이펙트 이름은 원본
  검색 가능하게 유지하되 공개 모델 사용과 비제휴를 설명에 명시한다.

## 도입 절차 (모델을 실제로 들일 때)

1. 원본 가중치 출처 URL + sha256을 `models.json`에 기록한다.
2. ncnn 변환(.param/.bin)은 직접 수행하고 변환 스크립트를 저장소에
   남긴다. 타인이 변환한 패키지는 출처 검증 부담이 커서 1순위로 두지
   않는다. 베이스가 이미 받는 모델은 베이스 다운로드 경로를 재사용한다.
3. 패키지 NOTICE에 모델명·출처·라이선스·위 리스크 근거를 기록한다.
4. 다운로드 온디맨드 + 해시 검증(AiModels.kt 방식)을 따른다. IPA에
   가중치를 동봉하지 않는다(용량·라이선스 표면 축소).
