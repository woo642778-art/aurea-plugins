# aurea-plugins

After Effects의 유명 이펙트들을 AUREA 앱에서 쓸 수 있게 다시 만든 독립 구현
플러그인 모음입니다. 앱에서 검색하면 원본 이펙트 이름 그대로 찾을 수 있고,
컨트롤 구성과 룩은 원본에 최대한 가깝게 맞추되 코드·프리셋·에셋은 전부
새로 작성했습니다. 각 플러그인 설명에 원본 제작사와 무관하다는 문구가
들어 있습니다.

총 2648개 플러그인, 58개 벤더 번들 (2026-12-20).

Independent, from-scratch AUREA counterparts of well-known After Effects
effects: same searchable names and closely matching controls/look, own
maths, presets and assets. Not affiliated with or endorsed by the original
vendors.

## 구조

- `plugins/<slug>/` — 플러그인 소스 (`plugin.json` + `pass*.frag`)
- `tools/batches/*.py` — 배치별 생성 스크립트 (소스의 원본; 실행하면 재생성)
- `tools/shared.glsl` — 모든 패스에 prepend되는 공용 헬퍼
- `tools/pack_plugin.py` — AUREA SDK 패킹/검사 도구
- `tools/validate.py` — 전체 매니페스트·프리셋·이름 중복 검사
- `tools/glsl_check.mjs` — AUREA 헤더 스텁으로 GLSL 컴파일 검사
  (`npm install @webgpu/glslang` 필요)
- `tools/pack_all.py` — `dist/<Vendor>.zip` 번들 생성 (zip 안에
  `.aureaplugin` 파일들이 들어 있는 형태)
- `community/<pack>--<slug>/` — 공개 라이선스 커뮤니티 이펙트 519개를 AUREA로
  변환한 것 (독립 구현이 아닌 포트; 폴더마다 `NOTICE.txt`에 저작자·라이선스)
- `tools/ipa/` — 통합 IPA 조립 도구
- `docs/PLUGIN_SPEC.md` — 작성 규격
- `INVENTORY.md` — 완료/남은 작업 목록

## 빌드

```sh
python3 tools/batches/irrealix.py        # 배치 재생성 (필요한 것만)
python3 tools/validate.py                # 검사
node tools/glsl_check.mjs plugins/*      # GLSL 컴파일 검사
python3 tools/pack_all.py                # dist/ 번들 생성
```
