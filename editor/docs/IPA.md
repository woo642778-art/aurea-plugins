# IPA 빌드 (배치 12): unsigned IPA · 워크플로 블로커 · 사이드로딩

작성: 2026-12-27. 베이스 AbsentMotion v5.7.1(Apache-2.0). 목표는
macOS CI에서 unsigned IPA를 만들고 서명은 사이드로딩
(AltStore/SideStore/Sideloadly)에 맡기는 것이다. App Store 배포는
개발자 계정·심사·이름 정책 검토가 별도로 필요하다.

## 블로커의 정확한 지점

워크플로 파일 자체는 완성돼 있다: `editor/ci/editor-ios.yml`.
막힌 것은 **푸시**다.

- 이 저장소에 부여된 Muse GitHub App에는 `workflows` 권한이 없다.
  GitHub는 워크플로 권한 없는 GitHub App이 `.github/workflows/`
  아래 파일을 생성·수정하는 푸시를 거부한다
  ("refusing to allow a GitHub App to create or update workflow
  `.github/workflows/editor-ios.yml` without `workflows` permission").
- 그래서 완성본은 저장소 안 `editor/ci/editor-ios.yml`에 **로컬
  파일로만** 두고, 푸시 배치에서 제외한다. 기존
  `.github/workflows/editor-ios.yml`(시뮬레이터 빌드, 패치 0001만
  적용)도 같은 이유로 에이전트가 갱신할 수 없다.
- 우회(다른 경로에 워크플로 흉내, API 직접 호출 등)는 하지 않는다.
  권한 경계는 저장소 소유자가 푸는 것이다.

## 사용자가 직접 추가하는 절차 (1회)

1. GitHub 웹에서 저장소 `woo642778-art/aurea-plugins` 열기 →
   **Actions** 탭 → **New workflow** → **set up a workflow yourself**
   (또는 Code 탭에서 Add file → Create new file,
   경로 `.github/workflows/editor-ios.yml`).
   기존 파일이 있으면 그 파일을 열어 전체 내용을 교체한다.
2. 아래 "워크플로 파일 전체 내용"을 그대로 붙여넣고 커밋한다
   (main 직접 커밋 또는 PR 머지, 어느 쪽이든 워크플로 파일이
   main에 들어가면 된다).
3. **Actions** 탭 → **editor-ios-ipa** → **Run workflow**
   (configuration=Release 기본값) → 완료 후 아티팩트
   `editor-unsigned-ipa`에서 `AbsentMotion.ipa`와
   `AbsentMotion.ipa.sha256`를 내려받는다.
4. 이후 워크플로 수정이 필요하면 에이전트가 `editor/ci/` 사본을
   고치고, 사용자가 같은 방식으로 `.github/workflows/` 사본에
   반영한다. 두 사본이 어긋나지 않게 이 문서가 기준이다.

대안: 저장소 Settings → Integrations에서 Muse GitHub App에
`workflows` 권한을 추가하면 에이전트가 직접 푸시할 수 있다.
권한 범위를 넓히는 결정이라 기본값으로 요구하지 않는다.

## 워크플로가 하는 일

1. AbsentMotion v5.7.1 클론 (서브모듈 포함 시도, 실패 시 경고).
2. 호스트 패치 0001–0008을 순서대로 `git apply --check` 후 적용.
3. 카탈로그 에셋 스테이징: `catalog_pack_url` 입력이 있으면 그
   팩을 받고, 없으면 `editor/converted/`에서
   `tools/build_catalog.py --pack`으로 팩을 만들어 인덱스와 함께
   `upstream/shared/assets/aurea/`에 넣는다. `converted/`가
   저장소에 없으면 변환기로 기본 카탈로그를 재생성한다
   (이 경우 ML 메타데이터·재도입 22개가 빠질 수 있다 — 아래 잔여).
4. Skia iphoneos arm64 빌드 (캐시 키에 Skia 커밋 고정,
   `ios_use_simulator=false`, 나머지는 시뮬레이터 워크플로와 동일).
5. `AM_UNSIGNED=1 ios/build.sh iphoneos Release` —
   업스트림 스크립트가 서명 없이 빌드하고
   `ios/build/AbsentMotion.ipa`까지 만든다 (디버그 심볼 strip 포함).
6. IPA 검증: Payload 앱, 카탈로그 에셋 포함, `_CodeSignature`
   부재(unsigned 확인), sha256 기록. 아티팩트 업로드.

로컬 macOS에서도 같은 순서로 만들 수 있다: 업스트림 클론 → 패치
적용 → 카탈로그 스테이징 → Skia 디바이스 빌드
(`ios/SPIKE.md`의 Device build 절) →
`AM_UNSIGNED=1 AM_SKIA_LIBS=<skia out> ios/build.sh iphoneos Release`.

## 사이드로딩 안내

unsigned IPA는 그대로 설치되지 않는다. 사이드로딩 앱이 사용자의
Apple ID로 재서명한다. iPad에서 **설정 → 개인정보 보호 및 보안 →
개발자 모드**를 먼저 켠다(재시작 필요, Mac 연결 후 표시될 수 있음).

- **SideStore** (권장, PC 상시 연결 불필요): sidestore.io 안내대로
  SideStore와 페어링 파일·VPN 앱을 설치한 뒤, SideStore
  **My Apps → +** 에서 `AbsentMotion.ipa` 선택. 7일 서명은
  SideStore가 갱신한다.
- **AltStore**: Mac에 AltServer 설치 → 케이블로 iPad에 AltStore
  설치 → IPA를 AirDrop/파일 앱으로 iPad에 복사 → AltStore
  **My Apps → +** 에서 선택. AltServer가 닿는 동안 7일 서명 갱신.
- **Sideloadly / Feather**: 각 앱 안내대로 IPA를 넣고 Apple ID로
  서명해 설치.
- 무료 Apple ID는 사이드로딩 앱 3개까지, 서명 7일 만료가 기본이다.
  유료 개발자 계정($99/년)이면 만료가 1년으로 늘고 TestFlight
  경로도 열린다.
- 앱 이름·아이콘은 아직 업스트림 그대로다. 배포 전 자체 이름으로
  바꾸는 작업(상표 미사용 원칙)이 남아 있다.

## 검증 상태와 잔여

- 이 환경에는 macOS/Xcode가 없어 IPA를 실제로 만들거나 디바이스에
  설치해 보지 못했다. 워크플로 YAML 문법과 패치 적용 순서
  (0001–0008 순차 `git apply --check`)까지가 로컬 검증 범위다.
  첫 CI 실행이 컴파일 검증의 시작점이다.
- 러너 Xcode가 업스트림 iOS SDK 요구보다 오래되면 앱 빌드 단계에서
  먼저 실패한다. 그 경우 러너 이미지를 올린다(업스트림 패치로
  우회하지 않는다).
- `editor/converted/`(215MB)가 저장소에 없으면 CI 재생성 카탈로그는
  기본 변환분만 포함한다. 재도입 22개와 ML 메타데이터까지 포함한
  팩을 쓰려면 (a) `catalog.zip`을 릴리스 에셋으로 올리고
  `catalog_pack_url`로 넘기거나, (b) 워크플로에 소스 아카이브 복원
  단계를 추가한다. 어느 쪽이든 저장소 소유자 결정 사항이다.
- 서명된 배포, 자체 이름/아이콘, 크레딧 화면의 NOTICE 표시는
  배포 전 잔여다.

## 워크플로 파일 전체 내용

`editor/ci/editor-ios.yml`와 동일하다. `.github/workflows/editor-ios.yml`
로 붙여넣을 내용:

```yaml
# iOS unsigned IPA build for the AbsentMotion-based editor (batches 11-12).
#
# LOCAL FILE ONLY -- do not push as-is. The Muse GitHub App granted to
# this repository does not have the `workflows` permission, so any push
# that creates or updates a file under .github/workflows/ is rejected
# by GitHub ("refusing to allow a GitHub App to create or update
# workflow ... without `workflows` permission"). The repository owner
# adds this file manually as .github/workflows/editor-ios.yml; see
# editor/docs/IPA.md for the exact procedure. Until then this copy in
# editor/ci/ is the source of truth and is excluded from push batches.
#
# What it does: clones AbsentMotion v5.7.1 (Apache-2.0), applies host
# patches 0001-0008 in order, stages the compat catalog assets
# (catalog-index.json + catalog.zip into shared/assets/aurea/), builds
# Skia for iphoneos arm64 (cached), then builds the app unsigned via
# upstream ios/build.sh, which writes ios/build/AbsentMotion.ipa.
# Signing is left to sideloading (AltStore/SideStore/Sideloadly).
name: editor-ios-ipa

on:
  workflow_dispatch:
    inputs:
      configuration:
        description: "Xcode configuration"
        type: choice
        options: [Release, Debug]
        default: Release
      catalog_pack_url:
        description: "Optional URL of a prebuilt catalog.zip (else built from editor/converted or regenerated)"
        type: string
        default: ""

permissions:
  contents: read

jobs:
  ios-ipa:
    # Upstream iOS uses recent SDK features (see ios/SPIKE.md); if the
    # runner's Xcode is too old the app build step fails first -- bump
    # the runner image rather than patching upstream.
    runs-on: macos-15
    timeout-minutes: 240
    steps:
      - uses: actions/checkout@v4

      - name: Clone AbsentMotion v5.7.1
        run: |
          git clone --branch v5.7.1 --depth 1 \
            https://github.com/Comett1225/AbsentMotion.git upstream
          cd upstream
          git submodule update --init --recursive || \
            echo "::warning::submodule init incomplete (FFamp relative URL?)"

      - name: Apply host patches 0001-0008
        run: |
          cd upstream
          for patch in ../editor/host/patches/*.patch; do
            echo "== $patch"
            git apply --check "$patch"
            git apply "$patch"
          done
          git diff --stat

      - name: Stage compat catalog assets
        env:
          CATALOG_PACK_URL: ${{ inputs.catalog_pack_url }}
        run: |
          mkdir -p upstream/shared/assets/aurea
          if [ -n "$CATALOG_PACK_URL" ]; then
            curl -fL "$CATALOG_PACK_URL" -o upstream/shared/assets/aurea/catalog.zip
            cp editor/catalog/catalog-index.json upstream/shared/assets/aurea/
          else
            count=$(ls editor/converted/*.json 2>/dev/null | wc -l | tr -d ' ')
            if [ "$count" -lt 2000 ]; then
              echo "::warning::editor/converted not in repo ($count files); regenerating base catalog. ML metadata / reintroduced effects need the restored archive step in editor/docs/IPA.md."
              python3 editor/tools/convert.py --catalog --root "$PWD" editor/converted
            fi
            python3 editor/tools/build_catalog.py \
              --pack upstream/shared/assets/aurea/catalog.zip --check
            cp editor/catalog/catalog-index.json upstream/shared/assets/aurea/
          fi
          ls -lh upstream/shared/assets/aurea/

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Cache Skia iphoneos build
        id: skia-cache
        uses: actions/cache@v4
        with:
          path: upstream/third_party/skia/out/ios-arm64
          key: skia-ios-arm64-95ee33d7ec7791ab9c071675710a14fe6408ae4f-v1

      - name: Build Skia for iphoneos
        if: steps.skia-cache.outputs.cache-hit != 'true'
        run: |
          cd upstream
          SKIA=third_party/skia
          COMMIT=95ee33d7ec7791ab9c071675710a14fe6408ae4f
          if [ ! -d "$SKIA" ]; then
            git init -q "$SKIA"
            git -C "$SKIA" remote add origin https://skia.googlesource.com/skia
            git -C "$SKIA" fetch -q --depth 1 origin "$COMMIT"
            git -C "$SKIA" checkout -q FETCH_HEAD
          fi
          python3 tools/skia_sync.py "$SKIA"
          for p in tools/skia-patches/*.patch; do
            git -C "$SKIA" apply --check "$GITHUB_WORKSPACE/upstream/$p" 2>/dev/null && \
              git -C "$SKIA" apply "$GITHUB_WORKSPACE/upstream/$p" || true
          done
          GN="$(tools/build_gn.sh | tail -n 1)"
          mkdir -p "$SKIA/out/ios-arm64"
          cat > "$SKIA/out/ios-arm64/args.gn" <<'ARGS'
          target_os = "ios"
          target_cpu = "arm64"
          ios_use_simulator = false
          ios_min_target = "17.0"
          skia_ios_use_signing = false
          is_official_build = true
          is_debug = false
          is_component_build = false
          skia_enable_ganesh = true
          skia_enable_graphite = true
          skia_use_metal = true
          skia_use_gl = false
          skia_use_vulkan = false
          skia_use_dawn = false
          skia_enable_tools = false
          skia_enable_pdf = false
          skia_use_dng_sdk = false
          skia_use_piex = false
          skia_use_libavif = false
          skia_use_libjxl_decode = false
          skia_use_perfetto = false
          skia_enable_skottie = false
          skia_use_icu = true
          skia_use_harfbuzz = true
          skia_enable_skshaper = true
          skia_enable_skparagraph = true
          skia_use_system_expat = false
          skia_use_system_freetype2 = false
          skia_use_system_harfbuzz = false
          skia_use_system_icu = false
          skia_use_system_libjpeg_turbo = false
          skia_use_system_libpng = false
          skia_use_system_libwebp = false
          skia_use_system_zlib = false
          skia_use_partition_alloc = false
          ARGS
          "$GN" gen "$SKIA/out/ios-arm64" --root="$SKIA"
          ninja -C "$SKIA/out/ios-arm64" -j4 \
            libskia.a libskshaper.a libskparagraph.a libskunicode_icu.a \
            libskunicode_core.a pathops libskcms.a libharfbuzz.a libicu.a \
            libpng.a libjpeg.a libwebp.a libwuffs.a libzlib.a libexpat.a \
            libfreetype2.a

      - name: Build unsigned IPA (iphoneos)
        env:
          CONFIGURATION: ${{ inputs.configuration }}
        run: |
          cd upstream
          brew list ninja >/dev/null 2>&1 || brew install ninja
          brew list cmake >/dev/null 2>&1 || brew install cmake
          AM_UNSIGNED=1 \
          AM_SKIA_LIBS="$PWD/third_party/skia/out/ios-arm64" \
            sh ios/build.sh iphoneos "$CONFIGURATION"
          ls -lh ios/build/AbsentMotion.ipa

      - name: Verify IPA contents
        run: |
          IPA=upstream/ios/build/AbsentMotion.ipa
          unzip -l "$IPA" | grep -E "Payload/[^/]+\.app/Info.plist" 
          unzip -l "$IPA" | grep "assets/aurea/catalog-index.json"
          unzip -l "$IPA" | grep "assets/aurea/catalog.zip"
          if unzip -l "$IPA" | grep -q "_CodeSignature"; then
            echo "::error::IPA is signed; expected unsigned for sideloading"
            exit 1
          fi
          shasum -a 256 "$IPA" | tee upstream/ios/build/AbsentMotion.ipa.sha256

      - name: Upload unsigned IPA
        uses: actions/upload-artifact@v4
        with:
          name: editor-unsigned-ipa
          path: |
            upstream/ios/build/AbsentMotion.ipa
            upstream/ios/build/AbsentMotion.ipa.sha256
          if-no-files-found: error
```

## CI 실행 #1 실패 (2026-12-27) 와 수정

- 실행 #1 (run 52123590282, head ff7e8f3f): 패치 적용·카탈로그
  스테이징까지 성공, **Build Skia for iphoneos** 단계에서 2분 11초 만에
  실패. 로그 본문은 커넥터/API 무인증으로 조회 불가(403), 단계·시간·
  주석으로 특정했다.
- 추정 원인: 워크플로에 인라인으로 지어낸 Skia GN 인자 집합이
  업스트림이 검증한 인자(`tools/skia-args.gn` + SPIKE.md iOS 조정)와
  달랐고, ninja/cmake 설치가 Skia 단계 뒤에 있었다.
- 수정: Skia 빌드를 `editor/ci/build_skia_ios.sh`로 분리(저장소
  파일이라 workflows 권한 없이 푸시 가능), 인자를 업스트림
  `tools/skia-args.gn`에서 유도해 iOS 디바이스로 재타깃, ninja/cmake
  선행 설치, `set -ex`로 로그 가시성 확보, 캐시 키 v2.
- 남은 사용자 작업: `.github/workflows/editor-ios.yml` 내용을
  `editor/ci/editor-ios.yml` 최신본으로 교체해 커밋하고 다시 실행.
  이후 Skia 수정은 스크립트만 고치면 된다.
