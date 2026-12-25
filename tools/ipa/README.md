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
| `loader/` | 첫 실행 때 내장 플러그인을 AUREA 자체 설치 기능으로 넣는 dylib (`build.sh`, `test/run.sh`) |
| `build_ipa.py` | 조립: 이펙트 슬롯 4,096 → 16,384, dylib 로드 명령, `BundledPlugins/` 추가 |
| `exclude.txt` | AUREA에 같은 이름으로 이미 있는 이펙트 |

```sh
python3 tools/ipa/port_sksl.py --maki MakiMotion.app --tm AbsentMotion.app --names names.json --out ports --report ports.json
python3 tools/ipa/compile_check.py ports/*
python3 tools/ipa/compare_render.py --maki MakiMotion.app --tm AbsentMotion.app --ports ports --report ports.json --out cmp
python3 tools/ipa/port_all.py --tm AbsentMotion.app --maki maki.json --assets effects --engine effects.cpp --out ports --report ports.json
python3 tools/ipa/text_panel.py --tm AbsentMotion.app --out panels
tools/ipa/loader/build.sh AureaBundle.dylib && tools/ipa/loader/test/run.sh
python3 tools/ipa/build_ipa.py --ipa AUREA.ipa --dylib AureaBundle.dylib --zips zips --ports ports panels tools/ipa/bundled --out merged.ipa
```

로더 동작: AUREA가 켜지고 약 4초 뒤 설치 여부를 묻고, 한 번 실행에 최대 2,000개씩 설치합니다. 앱이 화면에서 벗어나면 멈추고,
설치 중 앱을 두 번 종료시킨 플러그인은 건너뛰며, 사용자가 지운 플러그인은 다시 넣지 않습니다. 엔진 시작이 8초를 넘으면 느려진다고 알리고, 13초를 넘으면 더 설치하지 않습니다.

라이선스가 없거나 권리 유보인 팩(Maki Classics, Nova 151, Ultra Motion, AfterMotionZ+/legacy)의 변환 결과는 저장소에 넣지 않습니다.
본인 기기에서만 쓰고 재배포하지 마세요. AUREA에 대응 기능이 없어 빠지는 것은 `native_effects.py`의 `NOT_IN_AUREA`에 있습니다.
