# 통합 AUREA IPA

AUREA 1.2.5(2251)를 베이스로, 이 저장소의 플러그인 번들과 공개 라이선스 커뮤니티 이펙트를 한 IPA에 담는 도구입니다.
IPA와 앱 바이너리는 저장소에 올리지 않습니다. 본인이 가진 IPA로 직접 조립하고, 결과물은 재배포하지 마세요.

| 파일 | 역할 |
|---|---|
| `port_sksl.py` | AbsentMotion 계열 SkSL 이펙트를 AUREA GLSL 플러그인으로 변환 (Apache-2.0, CC BY 4.0, GPL-3.0만) |
| `compile_check.py` | 모든 패스를 `glslangValidator`로 컴파일 |
| `compare_render.py` | 원본(Skia)과 포트(OpenGL)를 렌더해 픽셀 차이 측정. `--vary N`은 컨트롤을 무작위로 바꿔 비교 |
| `loader/` | 첫 실행 때 내장 플러그인을 AUREA 자체 설치 기능으로 넣는 dylib (`build.sh`, `test/run.sh`) |
| `build_ipa.py` | 조립: 이펙트 슬롯 4,096 → 8,192, dylib 로드 명령, `BundledPlugins/` 추가 |
| `exclude.txt` | AUREA에 같은 이름으로 이미 있는 이펙트 |

```sh
python3 tools/ipa/port_sksl.py --maki MakiMotion.app --tm AbsentMotion.app --names names.json --out ports --report ports.json
python3 tools/ipa/compile_check.py ports/*
python3 tools/ipa/compare_render.py --maki MakiMotion.app --tm AbsentMotion.app --ports ports --report ports.json --out cmp
tools/ipa/loader/build.sh AureaBundle.dylib && tools/ipa/loader/test/run.sh
python3 tools/ipa/build_ipa.py --ipa AUREA.ipa --dylib AureaBundle.dylib --zips zips --ports ports --exclude tools/ipa/exclude.txt --out merged.ipa
```

로더 동작: AUREA가 켜지고 약 4초 뒤 설치 여부를 묻고, 한 번 실행에 최대 1,500개씩 설치합니다. 앱이 화면에서 벗어나면 멈추고,
설치 중 앱을 두 번 종료시킨 플러그인은 건너뛰며, 사용자가 지운 플러그인은 다시 넣지 않습니다. 엔진 시작이 8초를 넘으면 설치를 멈춥니다.

가져오지 않은 것: 권리 유보 또는 라이선스가 없는 팩(AfterMotionZ+/legacy, Maki Classics, Nova 151, Ultra Motion),
셰이더가 아닌 엔진 기능(퍼펫, 리피터, 텍스트 애니메이터, 트래킹, 비트 반응 등 44개).
