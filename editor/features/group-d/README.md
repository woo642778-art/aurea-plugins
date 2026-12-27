# Group D — 협업 / 프로젝트 공유·병합 / True Motion 전용 이펙트 전수

자체 구현 (True Motion 소스 없음, APK 추출 없음). 베이스 AbsentMotion 5.7.1
(Apache-2.0) 위에 얹는 참조 구현 Python 모듈 + 테스트 + 호스트 패치 초안.

## 한계 (명시)

- **서버 없음**: 실시간 협업(presence, OT/CRDT 동기화, 계정/권한)은 구현하지
  않았다. 협업 = 로컬 프로젝트 패키지 파일 교환 + 동시 편집 시 3-way 병합.
- **True Motion 전용 이펙트 원본 열거 불가**: 카탈로그 3,126개 중 True Motion
  출처로 귀속 가능한 항목 0개. 인벤토리는 기존 카탈로그를 True Motion 성격
  영역(파티클/오디오 반응/그레이딩 등)으로 전수 분류한 커버리지 맵이며,
  원본 전용 이펙트 목록이 아니다. 소스가 확보되면 대조가 필요하다.
- 호스트 패치 `host/patches/0016-project-share-merge.patch`는 계약 헤더
  초안이다(구문 검증만 함, 호스트에 적용·빌드하지 않음). 병합/패키지 본체는
  호스트 JSON 레이어와 함께 이식해야 한다.

## 구성

- `versioning.py` — 버전 벡터(동시 편집 감지: equal/dominates/dominated/
  concurrent), 해시 체인 변경 로그(변조 탐지, `since(head)`).
- `package.py` — 결정적 ZIP 패키지 export/import. 매니페스트(포맷 버전,
  프로젝트 id, 버전 벡터, 변경 로그 head, 파일별 bytes+SHA-256) 검증,
  경로 탈출/중복/미등록 파일/해시 불일치 거부.
- `merge.py` — 3-way 병합. dict 키 단위, id 키 리스트(레이어/이펙트),
  키프레임(prop+time 또는 id) 단위 병합; 값 충돌, 양쪽 추가, 삭제-vs-수정,
  레이어 순서 충돌 검출. 정책 `manual`(기본: ours 유지 + 미해결 표시)/
  `ours`/`theirs`. 충돌은 정책과 무관하게 전부 보고.
- `inventory.py` + `inventory/` — 카탈로그 3,126개 전수 성격 분류
  (1차 분류 합계 = 3,126, 태그 중복 허용). `other`는 이름만으로 판정 불가.
- `tests/test_group_d.py` — 10개 테스트 (pytest 없이도 실행 가능).

## 실행

```
python3 inventory.py          # 인벤토리 재생성
python3 tests/test_group_d.py # 10/10
```
