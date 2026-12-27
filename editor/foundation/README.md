# Foundation — AE / Blender / FL Studio 토대 (참조 구현)

순수 Python(표준 라이브러리만) 참조 구현 + 단위 테스트. 호스트
(AbsentMotion v5.7.1 베이스 + 패치 0001~0016)에 이식할 때의 **수치
계약**이다: Kotlin/C++ 포팅은 이 모듈들과 같은 입력에 같은 출력을
내야 하며, 테스트가 그 기준이다.

기존 `editor/features/group-a~d`와의 중복 회피: group-c `model.py`
(컴포지션/키프레임 모델·Lottie/AE JSON 임포트), group-b `geom.py`
(벡터 패스), group-a `audio_anim.py`(오디오 반응 바인딩)는 그대로
두고, 여기서는 그 위에 얹는 **평가 엔진**만 구현했다 —
익스프레션/매트/프리컴프/마스크/카메라, 씬 그래프/모디파이어/노드/
NLA, 패턴/플레이리스트/믹서 DSP/템포맵.

## 구성

| 파일 | 내용 |
|---|---|
| `ae.py` | 컴포지션/레이어 트리, 키프레임 보간(linear/hold/bezier, 뉴턴 솔버), easy ease, 부모 체인 아핀 합성, 프리컴프 재귀 평가(스트레치/타임리맵/순환 검출), 트랙 매트(픽셀), 마스크 패스(베지어 평탄화+부호거리 페더/확장, 모드 합성), 3D 카메라 투영/역레이/롤, 익스프레션 안전 파서 |
| `blender.py` | 씬 그래프(부모/parent-inverse, depsgraph 순서), 메시(버텍스/엣지/폴리곤, Newell 노멀, 부피), 모디파이어 스택(mirror 병합, array 상대 오프셋, Catmull-Clark 서브디비전, AABB boolean), 머티리얼 노드 그래프 평가(체커/매핑/램프/수학/믹스/Principled GGX), 액션 F-커브 + NLA 스트립(repeat/블렌드/add), 렌더 타일 분할+워커 분배 |
| `flstudio.py` | 템포 맵(램프 해석 적분), 피아노 롤 노트→MIDI(재트리거/슬라이드), 퀀타이즈/스케일 스냅/아르페지오, 패턴/스텝 시퀀서(스윙), 플레이리스트 클립 펼치기(오프셋/루프/클리핑), 오토메이션 클립(텐션 커브), 믹서 DSP(게인/상수파워 팬/RBJ 바이쿼드 EQ 6종/컴프레서/딜레이, 센드 그래프 위상 평가, 솔로/뮤트), 노트 오디오 렌더 |
| `tests/` | 63개 수치 테스트 (`python3 -m unittest discover -s tests`) |

## 좌표·단위 계약 (포팅 시 반드시 동일하게)

- **AE**: 원점 좌상단, x→, y↓, z는 뷰어 반대 방향으로 증가.
  스케일/오퍼시티 %, 회전 도, 시간 초. 레이어 목록 index 0 = 최상단.
  아핀 행렬 `(a,b,c,d,e,f)`: `x'=a·x+c·y+e, y'=b·x+d·y+f`.
  카메라 기본 위치 `(w/2, h/2, -zoom)`, `zoom = focal_mm·w/film_mm`.
- **Blender**: Z-up 오른손, Euler XYZ(`T·Rz·Ry·Rx·S`), 애니메이션은
  프레임 단위, 4×4 행렬 row-major `M·[x,y,z,1]`.
- **FL**: PPQ 96, 스텝=16분음표(24틱), 믹서 레벨 dB, 팬 −1..1
  (상수 파워, 센터에서 채널당 unity로 정규화), 오디오 버퍼는
  `[[L,R],...]` float 프레임.

## 호스트 패치 연결 인터페이스 (제안: 패치 0017)

포팅 단위는 모듈당 Kotlin 파일 1개
(`shared/kotlin/app/absentmotion/foundation/{Ae,Blender,Fl}Foundation.kt`),
DSP 핫루프(바이쿼드/컴프레서/믹서 렌더)만 C++로 내린다. 아래 시그니처가
계약이며, 이름은 Python과 동일하게 유지한다.

### AE — 프레임 평가 파이프라인

```
evaluateComp(project, compName, t) -> List<LayerState>   // 아래→위 순서
LayerState { path, matrix(아핀), opacity 0..1, blendMode,
             trackMatte?, masks, sourceTime, is3d }
```

- 렌더러는 `LayerState`를 순서대로 합성한다. 매트 소스 레이어는
  이미 소비되어 목록에 없으므로, 호스트는 `trackMatte`가 가리키는
  레이어를 별도 렌더 타깃으로 그려 `applyTrackMatte` 규칙
  (alpha/luma × inverted, luma는 Rec.709·매트 알파 프리멀티플라이)
  으로 알파를 곱한다.
- 마스크는 `MaskPath.alphaAt(p)`를 셰이더로 옮길 때 평탄화 폴리곤을
  텍스처로 베이크하는 것을 권장(부호거리 계산은 CPU 계약 유지).
- 익스프레션: `evaluateExpression(src, ExpressionContext)` —
  컨텍스트에 `time/value/index/track/comp/seed/variables`를 채워 넣는
  것이 호스트 책임. 지원 문법: 사칙·거듭제곱·비교·논리·삼항,
  배열 리터럴/인덱스, `wiggle/loopOut/loopIn/linear/ease*/clamp/
  length/normalize/dot/min/max/pow/sin/cos/.../degreesToRadians/
  seedRandom/random/valueAtTime`, `thisComp.width/height/duration/
  frameDuration`. 그 외 이름은 `NameError` — 호스트 UI는 이를
  익스프레션 오류 배지로 표시하면 된다. `eval` 금지, 화이트리스트만.
- 3D 레이어는 `Camera3D.project/projectQuad`로 화면 쿼드를 얻고,
  패치 0006 카메라/라이트 uniform과 같은 값을 공유한다.

### Blender — 씬 평가 파이프라인

```
Scene.worldMatrices()      -> Map<name, Mat4>
Scene.evaluatedMeshes()    -> Map<name, Mesh>   // 모디파이어 적용+월드 변환
MaterialNodes.evaluate(uv, objectCoord, normal, view, light) -> RGB
evaluateNla(strips, frame, basePose) -> Pose    // (dataPath,index)->값
renderTiles(w,h,size,order) / distributeTiles(tiles, workers)
```

- `evaluatedMeshes` 결과는 패치 0010 씬 패스 스켈레톤의 입력이다.
  모디파이어 스택은 `[(type, params, enabled)]` 순서 리스트로 직렬화.
- 머티리얼 노드는 CPU 참조 평가가 계약이고, GPU 경로는 같은 노드
  타입 표(value/rgb/texcoord/mapping/checker/math/mix/color_ramp/
  principled/output)를 SkSL로 번역한다. Principled는 단일 방향광
  Lambert+GGX — 다중 라이트/환경광은 호스트가 합산한다.
- NLA 포즈는 `applyPoseToObject`로 오브젝트 TRS에 쓴 뒤
  `worldMatrices`를 다시 평가하는 순서(프레임당 1회).

### FL — 재생 스케줄 + 오디오 그래프

```
Playlist.flattenNotes(swing)        -> List<Note>        // 절대 틱
notesToMidi(notes)                  -> List<MidiEvent>   // off가 on보다 먼저
TempoMap.tickToSeconds/secondsToTick
Playlist.automationValue(name,tick) -> 파라미터 값 (min/max 스케일 적용)
Mixer.render(inputs, frames)        -> 마스터 버퍼
```

- 오디오 콜백은 틱 구간을 `TempoMap`으로 샘플 구간으로 바꾸고,
  `flattenNotes` 결과를 채널별 버퍼로 렌더(호스트 신스/샘플러)한 뒤
  `Mixer.render`에 넣는다. 센드는 post-fader 탭 → 타깃 pre-insert,
  센드 그래프 순환은 오류로 거부(피드백 딜레이는 `Delay` 이펙트 내부
  피드백으로만).
- 오토메이션은 블록 단위로 `valueAt`을 샘플링해 파라미터에 바인딩.

## 정직한 한계 (근사임을 명시)

- **Boolean은 AABB 수준**: intersect/union/difference 모두 축정렬
  박스 기준으로는 정확(차집합은 최대 6개 슬랩 분해)하지만, 임의
  메시 boolean(BMesh 연산)은 아니다. 호스트 UI에 "박스 boolean"으로
  표기할 것.
- **마스크 페더**는 부호거리 smoothstep 근사 — AE의 가변 페더
  (버텍스별 페더 포인트)는 미지원.
- **프리컴프에 걸린 매트/마스크**는 그룹 합성이 아니라 자식 전체에
  스탬프하는 단순화(렌더러가 그룹핑해야 함).
- **익스프레션**은 AE 전체 언어가 아닌 부분집합(위 목록). 레이어/
  컴포지션 간 참조(`comp().layer()`)는 `variables` 주입으로 우회.
- **Principled**는 단일 라이트 직접광만. 굴절/서브서피스/볼륨 없음.
- **믹서**: 모든 채널이 마스터로 합산되고 센드는 병렬 복사
  (FL 기본 동작과 동일). 채널별 마스터 센드 on/off는 미구현.
- 서브디비전은 크리즈/샤프 엣지 미지원, 경계 규칙 포함 표준 CC.

## 검증

```
cd editor/foundation && python3 -m unittest discover -s tests
# Ran 63 tests — OK (2026-12-28)
```

수치 검증 예: easy-ease 대칭성, 프리컴프 스트레치 소스시간, 카메라
레이 왕복, wiggle 결정성/유계/연속성, 큐브 부피·외향 노멀,
CC 서브디비전 정점/면 수와 코너 수축, boolean 차집합 부피,
템포 램프 해석적분 vs 수치적분, 바이쿼드 중심주파수 이득,
컴프레서 게인리덕션 정적곡선, 센드 체인 합산, 타일 완전 피복.

미검증: Kotlin/C++ 포팅, 디바이스 렌더/오디오 — 패치 0017 작업 시
이 테스트를 골든 케이스로 이식해 대조할 것.
