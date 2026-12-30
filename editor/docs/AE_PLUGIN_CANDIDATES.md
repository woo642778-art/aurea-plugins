# 오픈소스 AE 플러그인 실측 후보 (사용자 승인 대기)

조사: 2026-12-29 웹 검색. Flinch(MIT, v0.4.0)와
1순위 MSX1PaletteQuantizer(MIT, v0.8b)는 사용자 승인 후 실측
완료(STATE.md "MSX1PaletteQuantizer 실측"). 나머지 후보는
아직 다운로드·실행하지 않았다. 다음 실측은
사용자가 후보를 골라 승인한 뒤에만, 바이너리는 `/tmp`에만 두고
저장소에 커밋하지 않는 기존 방식으로 진행한다.

선정 기준: 라이선스가 명확할 것, Windows `.aex` 릴리스가 있을 것,
Flinch가 이미 덮은 축(SmartFX+GPU 선언+76 파라미터)과 다른 커버리지를
줄 것. SmartFX/GPU 여부는 README 등 공개 자료 기준이며, "미확인"은
실측 전까지 단정하지 않는다.

## 우선순위 후보

| # | 후보 | 라이선스 | Win .aex 릴리스 | SmartFX / GPU (공개 자료) | Flinch 대비 새 커버리지 |
|---|---|---|---|---|---|
| 1 (실측 완료 2026-12-29) | harayoki/MMSXX_MSX1PaletteQuantizer | MIT | 있음 (릴리스 7개) | SmartFX·MFR 지원, GPU 미지원 명시, 8bpc | SmartFX 8bpc 경로, Premiere 호환 플러그인. 작아서 첫 실측에 적합 |
| 2 | bryful/F-s-PluginsProjects (NF-Plugins) | MIT | 있음 (릴리스 25개, NF-*.aex 다수 + 레거시 F's) | 미확인 (MFR 대응 기록 있음) | 레거시 FRAME_SETUP/RENDER 경로, 일본 애니메이션계 이펙트 다수, 파라미터 다양성. 1개만 골라 실측 |
| 3 | MaisiORG/droplet-lab (DropletLab) | MIT | 있음 (릴리스 1개, DropletLab.aex) | CPU 멀티스레드 8/16bpc, 32bpc·GPU는 로드맵 | 시간 방향 캐시(인스턴스당 최대 약 1.5GB 주장), 시퀀스 데이터, 게스트 스레드 사용 여부 |
| 4 | Aodaruma/aod-AE-plugin | MPL-2.0 (+템플릿 출력 허가) | 있음 (릴리스 14개, windows zip, 이펙트 38종) | 미확인 | Rust 게스트(다른 CRT/panic/임포트 패턴), 작은 이펙트 다수 중 1개 |
| 5 | barium3/momentumjs (Momentum.aex) | MIT | 있음 (릴리스 zip에 .aex 포함) | Win CUDA/OpenCL GPU + CPU 폴백, mac Metal (README) | **실제 GPU 커널 디스패치 실측 후보** — 이번 슬라이스의 에뮬레이션 OpenCL 디바이스로 커널 등록 인터셉트 측정 가능. 단 CEP 패널/스케치 데이터 의존이라 단독 렌더가 안 될 수 있음 |
| 6 | JUNKDOGE-JOE/after-effects-mcp (AeMcpNative) | MIT | 있음 (windows-x64.aex) | AEGP (이펙트 아님) | AEGP EntryPointFunc 경로, AEGP suite 커버리지. 렌더 실측은 아님 |
| 7 | samyuu/AetPlugin | MIT | 있음 (2022 릴리스, AE v10+ Win) | 구 SDK, SmartFX/GPU 해당 없음(추정) | 임포트/익스포트형, 파일 IO, DirectXTex/zlib 내장, 구버전 ABI |

## 보류 (라이선스/형태 미확인 — 승인 전 재조사 필요)

- rebuildup/LiteGlow: DirectX GPU SmartRenderGPU + HLSL 커널이 공개
  커밋으로 확인되나 라이선스와 .aex 릴리스 유무 미확인. DX 경로는
  우리 에뮬레이션으로 실행 불가(문서 AE_GPU_KERNEL_PATH.md)라
  CPU 폴백/거부 동작 측정용으로만 가치.
- Kiri-Innovation Gaussian Splatting: 릴리스 .aex 있음, 라이선스
  미확인, OpenGL(glad/glfw) 의존.
- iamjoshuadavies/corridorkey-ae: 인스톨러 exe 형태 + Python/ML
  가중치 다운로드 구조라 단독 .aex 실측에 부적합. 라이선스 미확인.
- xjuanfxx/AeTint: GPL-3.0, AEGP 로더 + 별도 DLL. 실측만 하고 코드
  편입은 하지 않는 조건이면 가능하나 우선순위 낮음.
- maxaeexe/dlss5-after-effects: MIT 표기이나 NVIDIA DLSS 바이너리
  의존이 예상돼 제외.

## 권장 순서 (승인 요청 시)

1. ~~MSX1PaletteQuantizer~~ — 실측 완료(2026-12-29, STATE.md).
2. NF-Plugins 중 1개 — 레거시 경로 커버리지.
3. DropletLab — 시간 캐시/스레드.
4. aod 중 1개 — Rust 게스트.
5. Momentum.aex — GPU 커널 인터셉트 실측 (에뮬레이션 디바이스).
6. AeMcpNative — AEGP 경로.

각 실측에서 기록할 것: 해시, readers 파싱, 임포트/익스포트,
missing_imports/missing_suites, 도달 셀렉터, 렌더 수치(항등/비항등),
명령 수·시간, 새로 고친 호스트 결함. 바이너리 저장소 미커밋.

## 출처 (2026-12-29 검색)

- https://github.com/harayoki/MMSXX_MSX1PaletteQuantizer
- https://github.com/bryful/F-s-PluginsProjects
- https://github.com/MaisiORG/droplet-lab?ref=bitsexplorer
- https://github.com/Aodaruma/aod-AE-plugin/releases/tag/main-prerelease-260122-2
- https://github.com/barium3/momentumjs
- https://github.com/JUNKDOGE-JOE/after-effects-mcp
- https://github.com/samyuu/AetPlugin
- https://github.com/xjuanfxx/flinch (실측 완료분)
