# AbsentMotion에 이펙트 넣기

공식 AbsentMotion 5.7.1 iOS IPA에 Maki Motion, True Motion, 그리고 이 저장소의 AUREA 플러그인을 내장 이펙트로 넣는 도구입니다. IPA와 앱 파일은 저장소에 올리지 않습니다.

## 순서

| 단계 | 도구 | 하는 일 |
|---|---|---|
| 1 | `../maki/build_packs.py` | AUREA GLSL 플러그인을 SkSL JSON으로 변환 |
| 2 | `../maki/lighten.py` | 셰이더 최적화, 여러 플러그인이 공유하는 마무리 설정을 기본값으로 고정 |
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
- 다른 앱의 이펙트에는 각자의 이용 조건이 있습니다. 출처와 조건은 IPA의 `assets/licenses.txt`에 적힙니다.
