# 통합 AUREA IPA

AUREA 1.2.5(2251)를 베이스로, 이 저장소의 플러그인 번들과 공개 라이선스 커뮤니티 이펙트를 한 IPA에 담는 도구입니다.
IPA와 앱 바이너리는 저장소에 올리지 않습니다. 본인이 가진 IPA로 직접 조립하고, 결과물은 재배포하지 마세요.

| 파일 | 역할 |
|---|---|
| `port_sksl.py` | AbsentMotion 계열 SkSL 이펙트를 AUREA GLSL 플러그인으로 변환 (Apache-2.0, CC BY 4.0, GPL-3.0만) |
| `port_all.py` | True Motion과 Maki 계열의 모든 셰이더, 다중 패스, 스크립트 이펙트를 플러그인으로 변환 |
| `native_effects.py` | True Motion 엔진에 내장된 도구를 AUREA용으로 다시 쓴 코드와, AUREA 기본 기능으로 대신하는 목록 |
| `aureascript.mjs` | 모션 스크립트를 AUREA `frame.js`로 변환 |
| `text_panel.py`, `text_panel.js` | 텍스트 이펙트를 모은 패널 플러그인 생성 |
| `bundled/` | 직접 작성한 플러그인 (MIT) |
| `self_backdrop.txt` | 아래 레이어를 고르기 전에는 자기 레이어를 읽는 이펙트 |
| `compile_check.py` | 모든 패스를 `glslangValidator`로 컴파일 |
| `compare_render.py` | 원본(Skia)과 포트(OpenGL)를 렌더해 픽셀 차이 측정. `--vary N`은 컨트롤을 무작위로 바꿔 비교 |
| `repair.py` | AUREA가 거부하는 `plugin.json`을 규칙에 맞게 수정 (`visible_if` 연결, 프리셋 값 범위). `tools/pack_plugin.py`도 사용 |
| `groups.py` | 플러그인마다 AUREA 이펙트 브라우저의 어느 묶음에 들어갈지 결정 |
| `truemotion.py` | 도구 페이지: True Motion+ 앱을 필요할 때만 여는 부품으로 변환 |
| `python_runtime.py` | 동영상 다운로더: iOS용 CPython 3.14와 yt-dlp |
| `loader/` | 내장 플러그인을 설치 과정 없이 연결하고, 묶음에 나눠 넣고, 가져오기 형식을 늘리고, 도구 페이지를 여는 dylib (`build.sh`, `test/run.sh [loader\|import]`) |
| `loader/Builtin.m`, `Unpack.c` | 내장 플러그인 풀기, 연결, 묶음 등록. zstd 1.5의 단일 파일 소스(`zstandard` 소스 패키지의 `zstd/zstd.c`)가 필요 |
| `loader/Tools.m`, `PyCore.c`, `python/`, `ui/` | 도구 페이지, 동영상 다운로더, 결과를 타임라인에 바로 넣기 |
| `loader/Import.m` | 가져온 파일 판별, ZIP 묶음 해제, 변환, 패키지 작성 |
| `loader/convert/` | ISF, GL Transitions, Shadertoy, GLSL, Pixel Bender, DCTL, .cube를 플러그인으로 바꾸는 변환기 (iPhone에서는 JavaScriptCore, PC에서는 `cli.mjs`) |
| `loader/convert/test/` | 변환 결과를 원본과 비교: `glsl_ref.py`(원본 GLSL), `dctl_ref.py`(CPU에서 실행한 DCTL) |
| `build_ipa.py` | 조립: 이펙트 슬롯 4,096 → 16,384, 설치 때 시험 프레임 제한 1초 → 약 3초, dylib 로드 명령, `BuiltInPlugins/` 추가 |
| `exclude.txt` | AUREA에 같은 이름으로 이미 있는 이펙트 |

```sh
python3 tools/ipa/port_sksl.py --maki MakiMotion.app --tm AbsentMotion.app --names names.json --out ports --report ports.json
python3 tools/ipa/compile_check.py ports/*
python3 tools/ipa/compare_render.py --maki MakiMotion.app --tm AbsentMotion.app --ports ports --report ports.json --out cmp
python3 tools/ipa/port_all.py --tm AbsentMotion.app --maki maki.json --assets effects --engine effects.cpp --out ports --report ports.json
python3 tools/ipa/text_panel.py --tm AbsentMotion.app --out panels
ZSTD=zstd.c tools/ipa/loader/build.sh AureaBundle.dylib && tools/ipa/loader/test/run.sh
python3 tools/ipa/build_ipa.py --ipa AUREA.ipa --dylib AureaBundle.dylib --zips zips --ports ports panels tools/ipa/bundled --cache cache \
  --truemotion TRUEMOTION.ipa --python-support Python-3.14-iOS-support --wheels wheels --python python3.14 --out merged.ipa
```

## 내장 플러그인

- 플러그인은 `Aurea.app/BuiltInPlugins/packs/*.zst`에 묶여 있고, 셰이더는 AUREA의 컴파일러가 만든 `.cache/*.spv`까지 함께 있습니다. 하나씩 압축하는 것보다 약 4분의 1 크기이고, IPA의 파일 수도 약 40,000개에서 8,600개로 줄어듭니다. 기기에서 컴파일하지 않습니다. 시뮬레이션을 쓰는 플러그인만 AUREA가 켜질 때마다 컴파일합니다.
- 새 IPA를 처음 열 때 로더(`Unpack.c`)가 묶음을 `Application Support/AureaBundle/packs/<빌드>/`에 풉니다(약 720MB, iCloud 백업 제외). 첫 화면을 최대 6초만 붙잡고, 그때까지 풀지 못한 것은 뒤에서 마저 푼 뒤 다음 실행에서 연결합니다. 중간에 꺼지면 끝난 묶음 다음부터 이어서 풉니다.
- AUREA가 플러그인을 읽기 직전에 로더가 `Documents/Plugins/<id>`에 심볼릭 링크를 만듭니다. 사용자가 AUREA에서 지운 것은 다시 만들지 않고, 사용자가 직접 설치한 폴더는 건드리지 않습니다.
- 그림은 앱에 한 번씩만 들어 있고(`shared.tsv`), 로더가 그 그림을 쓰는 플러그인의 폴더에 링크를 만듭니다.
- 이전 버전의 로더가 설치한 폴더는 링크로 바꿉니다. 버전이 더 높으면 그대로 둡니다.
- 플러그인을 읽는 도중 앱이 꺼지면 다음 실행에서는 절반만 연결하고 그 사실을 알립니다. 메모리가 3GB 이하인 기기에서는 처음부터 줄여서 연결합니다.
- 이펙트 브라우저의 "Plugins" 묶음 대신 색, 블러, 왜곡 같은 AUREA 기본 묶음에 들어갑니다(`groups.py`). 앱 코드가 예상과 다르면 이 단계만 건너뜁니다.

`--cache`는 `<id>/.cache/*.spv`가 있는 폴더입니다. 먼저 `--prepare DIR`로 앱에 들어갈 상태의 플러그인을 쓰고, AUREA가 그 폴더를 한 번 읽게 해서 만듭니다. 파일 이름에 소스의 해시가 들어가므로 셰이더를 고치면 다시 만들어야 합니다.

IPA 크기를 줄이는 처리: 자체 제작 셰이더의 주석 제거(다른 저작자의 소스는 그대로), PNG 무손실 재압축, 도구 페이지의 이펙트 미리보기 그림 축소, 도구 페이지의 도움말과 이펙트 이름은 영어와 한국어만 포함. `Pillow`와 `zstandard`가 필요하고, `deflate`와 `pyoxipng`가 있으면 더 작아집니다.

## 도구 페이지

Collaboration, Compress, Trim, Extract Audio, Make a GIF, Merge, Video Downloader, Enhance Image, Split into layers, Smooth Slowmo, Convert Image, Alight Motion 가져오기. iOS 17 이상이 필요하고, 동영상 다운로더는 iOS 16.3부터 동작합니다.
다운로더는 yt-dlp로 받은 파일을 사진 앱을 거치지 않고 타임라인에 넣습니다. DRM이 걸린 영상은 받지 않습니다.

## 가져오기 확장

AUREA의 플러그인 가져오기에서 파일을 고르면 먼저 `Import.m`이 읽습니다.

- `.aureaplugin`과 패키지 ZIP은 그대로 AUREA에 넘깁니다. AUREA가 거부할 `plugin.json`이면 `repair.py`와 같은 규칙으로 수정한 사본을 넘깁니다.
- 플러그인이 여러 개인 ZIP(ZIP 안의 ZIP, 풀린 폴더, 셰이더 포함)은 첫 번째를 AUREA의 확인 화면으로 설치하고 나머지는 한 번 물은 뒤 이어서 설치합니다.
- `.fs`(ISF), `.glsl`, `.frag`, `.pbk`, `.dctl`, `.cube`, Shadertoy JSON은 iPhone 안에서 변환합니다. 이미지나 다른 파일을 쓰면 ZIP 하나로 묶어야 합니다.
- 파일 앱의 `AUREA/PluginInbox` 폴더에 넣은 파일은 앱을 열 때 한꺼번에 설치합니다. 결과는 `Installed`, `Failed`, `Result.txt`에 남습니다.

읽지 못하는 것: `.aex`, `.plugin`, `.ofx`, `.8bf`(PC용 실행 코드), `.dctle`(암호화), RAR, 7Z, 이미지를 한 패스에 11개 넘게 읽는 셰이더, 3D 텍스처, 버텍스 셰이더로 모양을 만드는 셰이더.
근사로 바뀌는 것: 이전 결과를 계속 쌓는 버퍼(AUREA는 이전 프레임의 입력만 줍니다), 소리 파형, 밉맵.

공개 저장소 원본으로 확인한 결과(소프트웨어 렌더러, iPhone 실기 아님):

| 형식 | 변환 및 컴파일 | 원본과 비교 |
|---|---|---|
| ISF (Vidvox ISF-Files) | 325 / 327 | 비교 가능한 152개 중 147개 일치 |
| GL Transitions | 501 / 501 | 비교 가능한 447개 중 445개 일치 |
| DCTL (2개 저장소) | 383 / 387 | 노이즈, 경계값 계산에서 차이가 나는 것이 있음 |
| Pixel Bender | 26 / 26 | 눈으로만 확인 |
| Shadertoy 예제 | 16 / 28 | 눈으로만 확인 |

라이선스가 없거나 권리 유보인 팩(Maki Classics, Nova 151, Ultra Motion, AfterMotionZ+/legacy)의 변환 결과는 저장소에 넣지 않습니다.
본인 기기에서만 쓰고 재배포하지 마세요. AUREA에 대응 기능이 없어 빠지는 것은 `native_effects.py`의 `NOT_IN_AUREA`에 있습니다.
