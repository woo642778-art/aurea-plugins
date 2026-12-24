# AbsentMotion에 이펙트와 기능 넣기

공식 AbsentMotion 5.7.1 iOS IPA에 Maki Motion, True Motion, 그리고 이 저장소의 AUREA 플러그인을 내장 이펙트로 넣는 도구입니다. IPA와 앱 파일은 저장소에 올리지 않습니다.

## 순서

| 단계 | 도구 | 하는 일 |
|---|---|---|
| 1 | `../maki/build_packs.py` | AUREA GLSL 플러그인을 SkSL JSON으로 변환 |
| 2 | `../maki/lighten.py` | 셰이더 최적화, 여러 플러그인이 공유하는 마무리 설정을 기본값으로 고정. Overall7부터는 고유 설정도 섹션 안에 있으므로 이전 변환 결과를 `--before`로 줍니다 |
| 3 | `truemotion.py` | True Motion 이펙트를 AbsentMotion 형식으로 변환 |
| 4 | `collect.py` | 전부 한 폴더로 모으고 이름 충돌, 분류, 반복문 문법을 정리 |
| 5 | `look.py` | 렌더링 결과에서 빈 화면, 변화 없음, 중복을 찾음 |
| 6 | `engine/patch_engine.py` | iOS 엔진의 세 곳을 바꿈 |
| 7 | `build_ipa.py` | IPA 조립. 바꾸지 않은 파일은 바이트 그대로 복사 |
| 8 | `check_ipa.py` | 원본과 비교하고 추가한 파일을 모두 열어 확인 |

## 엔진 변경

`AmEngine`(arm64)에서 바뀌는 곳은 다음뿐이며, 원래 바이트가 다르면 도구가 멈춥니다.

1. 내장 이펙트도 여러 패스, 반복, 조건을 쓸 수 있게 분기 하나를 `nop`으로 바꿉니다. 추가 이펙트에는 원래 허용되는 기능입니다.
2. 이펙트를 읽는 호출 한 곳과 찾는 함수 한 곳을 `engine/lazy.c`로 잇습니다. `/*lazy*/`로 시작하는 이펙트는 처음 쓰일 때 컴파일됩니다. 이 변경이 없으면 시작할 때 수천 개를 한꺼번에 컴파일해 메모리를 1 GB 넘게 씁니다.

`engine/check_patch.py`는 바뀐 실제 바이너리를 ARM 에뮬레이터에서 실행해 레지스터, 스택, 메모리, 조회 결과를 확인합니다.

## 추가한 기능

`app/plus.patch`는 공개된 AbsentMotion 5.7.1 소스(`v5.7.1`)에 적용하는 패치입니다. 새 코드는 대부분 `shared/kotlin/app/absentmotion/plus`에 있고, 다른 앱의 코드는 들어 있지 않습니다.

| 묶음 | 기능 |
|---|---|
| 스마트 편집 | 무음 자르기, 비트에 맞춰 자르기, 사람 따라가기, 두 곡 템포 맞추기 |
| 애니메이션 | 오디오 반응, BPM 격자와 바운스, 수식, 위글 편집기, 키프레임 도구(프레임 보류 포함), 값 복사와 붙여넣기, 대형 안무, 두 마디 관절(IK), 물리 |
| 레이어 | 반복 복제, 레이어 순서대로 놓기, 값 연결, 단어별 자막, 부모 레이어 찾기, 레이어 폴더 |
| 파일 | LUT(.cube), PSD와 PSB, 프레임을 사진 레이어로 |
| 앱 | 이펙트 없이 미리보기, 편집 시간, 테마 3개, 강조색 7개, 색상 코드 복사와 붙여넣기, 설정 검색, 화면 요소 크기, 시작 화면, 터치 위치 표시 |

`.github/workflows/absent-ios.yml`이 macOS에서 `AmApp`만 다시 빌드해 초안 릴리스에 올립니다. 그 파일을 `build_ipa.py --app`에 주면 IPA에 들어갑니다. `tests/`의 시험은 리눅스용 5.7.1 엔진으로 돌립니다.

## True Motion에 넣기

`build_ipa.py`는 True Motion v2.9.4(AbsentMotion 5.7.0 기반)와 v2.9(5.6.5 기반)도 받습니다. 앱 코드는 그대로 두고 데이터와 엔진 세 곳만 바꿉니다. 두 버전 모두 전체 소스가 공개되어 있지 않아 앱 자체를 다시 빌드할 수는 없습니다.

```
build_ipa.py --base "True Motion v2.9.4 iOS.ipa" ... --product "True Motion v2.9.4 (GPL-3.0)" --newer newer571 --plugin tm_plugin --title "True Motion+"
```

- 이펙트: v2.9.4의 2,609개에 5,111개(Maki Motion 2,204, 이 저장소 2,907)를 더해 7,720개입니다(v2.9는 2,608개라 7,719개). True Motion에서 변환한 975개는 원본이 이미 있으므로 넣지 않고, True Motion 이펙트와 이름과 결과가 같은 154개도 뺍니다.
- `--newer`: 5.7.1에서 고쳐졌고 5.6.5 엔진에서도 같은 그림이 나오는 `bend`, `oscillate`, `tile`, `tiles`입니다. v2.9.4에는 앞의 셋이 이미 들어 있어 `tiles`만 넣습니다.
- `tm_plugin/`: True Motion에 없는 도구를 담은 플러그인입니다(모든 키프레임 제거, 키프레임마다 멈춤, 프레임 끊어 움직이기, 다른 레이어의 값 가져오기, 단어별 자막). `test.js`는 True Motion의 플러그인 실행 코드로 시험합니다.

## 목록 파일

| 파일 | 내용 |
|---|---|
| `exclude.json` | 다른 시점의 프레임이 필요해서 AbsentMotion에서 의미가 없는 이펙트 |
| `duplicates.json` | 이름과 결과가 모두 같아 하나만 남긴 이펙트 |
| `gpu_only.json` | 정수 함수와 가변 배열 인덱스 때문에 GPU에서만 그려지는 이펙트 |
| `not_slimmed.json` | 최적화 전후 픽셀이 다르거나 비교할 수 없어 원래 코드를 넣은 이펙트 |

## 결과와 한계

- 5.7.1의 253개에 6,240개를 더해 6,493개입니다: Maki Motion 2,356, True Motion 975, 이 저장소 2,909.
- 리눅스용 5.7.1 엔진의 CPU 경로와 GPU 경로에서 그려 확인했습니다. 실제 iPhone에서 확인한 것은 아닙니다.
- 옮길 수 없는 것: 스크립트나 앱의 전용 기능으로 동작하는 이펙트, 암호화된 NodeMotion 팩, 컴파일된 Metal 셰이더만 있는 AUREA 내장 이펙트.
- 이 저장소의 이펙트는 `source-archive`의 Overall7(2026-12-24)에서 변환했습니다.
- 다른 앱의 이펙트에는 각자의 이용 조건이 있습니다. 출처와 조건은 IPA의 `assets/licenses.txt`에 적힙니다.
