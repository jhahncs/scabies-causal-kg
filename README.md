# 옴 이미지–인과 지식그래프 코드

논문을 바로 쓰기 전에, 매일 조금씩 실행 가능한 파이썬 코드를 쌓아가는 프로젝트다.

## 실행 방법 (Day 1)

외부 패키지 없이 Python 3.10 이상이면 된다.

저장소 루트에서 실행한다.

```bash
python3 main.py
python3 -m unittest discover -s tests -v
```

OptimusKG 실제 데이터 확인 (Day 4, 선택 의존성):

```bash
pip install optimuskg
OPTIMUSKG_CACHE_DIR=/path/outside/repo python3 main.py --optimuskg --keyword scabies
```

캐시(약 280MB)는 저장소 밖에 둔다. OptimusKG에는 "scabies" 질병 노드가
없어서 시드는 표현형 노드 하나만 잡힌다. 자세한 결과는 `PROGRESS.md` Day 4.

PanDerm 체크포인트 준비 상태 확인 (Day 5, torch 불필요):

```bash
python3 main.py --panderm-status
```

PanDerm 가중치는 공개돼 있지만 라이선스가 CC-BY-NC-ND 4.0(비상업 학술
연구 전용)이라 가중치와 상류 코드는 이 저장소에 넣지 않는다. 자세한
내용은 `reports/2026-12-15-day5.md`.

합성 에피소드 + OptimusKG 앵커 병합 (Day 6, 외부 패키지 불필요):

```bash
python3 main.py --anchored
```

OptimusKG에는 "scabies" 질병 노드가 없어서(Day 4), 우리 옴 노드
(`local:scabies`)를 직접 만들어 `MONDO_0004389 mite infestation`,
`HP_6000899 Positive skin scabies test`, 퍼메트린(`CHEMBL1525`),
크로타미톤(`CHEMBL3183440`)에 연결한다. 앵커 간선은 연관/`treated_by`
기록일 뿐 인과 주장이 아니다. 자세한 내용은
`reports/2026-12-16-day6.md`.

병원 메타데이터 CSV 입력 (Day 7, 합성 예시):

```bash
python3 main.py --csv-dir examples/synthetic_csv
```

`episodes`/`images`/`burrow_tracks`/`lesions`/`treatments` 5개 표를
검증해 관측 층 그래프를 만든다. 시간은 `*_day_offset` 상대 일수만
허용하고 환자 식별자·절대 날짜 컬럼은 거부한다. 자세한 내용은
`reports/2026-12-17-day7.md`.

굴 자국 기하 (Day 8): 같은 `--csv-dir` 실행이 `polyline_xy`에서 호 길이·현·굴곡도(tortuosity)를 계산해 기록된 길이와 비교한다. mm 환산은 배율이 주어질 때만 한다. 자세한 내용은 `reports/2026-12-18-day8.md`.

온톨로지 매핑 표 (Day 9, 외부 패키지 불필요):

```bash
python3 main.py --ontology-map
```

`mappings/ontology_mappings.csv`의 로컬 용어 16개를 HPO/UBERON/MONDO에
매핑한다. 출처를 확인한 행만 `verified`이고, 나머지는 `candidate`로
ID를 지어내지 않는다. Day 11 OLS 조회로 옴 자체는 MONDO:0004525로
verified 됐다. verified만 그래프에
적용된다. 자세한 내용은 `reports/2026-12-19-day9.md`.

메타패스 추출·후보 경로 순위화 (Day 10, 외부 패키지 불필요):

```bash
python3 main.py --metapath
```

후보 인과쌍 (X, Y)에 대해 기전 간선만 따르는 경로를 메타패스
(노드 타입–간선 타입 패턴)로 묶고, 간선 근거 강도 평균 × 온톨로지
방향 일관성으로 순위화한다. 관측·연관(`associated_with`)·증거
(`indicates`) 간선은 메타패스에 들어갈 수 없다. 점수는 검증 우선순위
초안일 뿐 인과 판정이 아니다. 자세한 내용은
`reports/2026-12-20-day10.md`.

candidate 온톨로지 ID 조회 (Day 11, 네트워크 필요, 표준 라이브러리만):

```bash
python3 main.py --ols-lookup
```

EBI OLS에서 candidate 행을 조회해 exact label / exact synonym /
no exact match로 분류한다. exact label만 `verified` 승격 대상이고,
동의어 일치와 이웃 용어는 사람이 판단한다. 자세한 내용은
`reports/2026-12-21-day11.md`.

PanDerm Large 추론 연결 (Day 12, GPU 머신에서 실행):

```bash
python3 main.py --panderm-preflight --checkpoint PATH --upstream-repo PATH
python3 main.py --panderm-encode IMAGE --checkpoint PATH --upstream-repo PATH --embedding-out output/embeddings/IMAGE.json
```

사전점검은 torch/CUDA/체크포인트/상류 클론 중 빠진 것을 이름으로 알려준다.
원본 임베딩 벡터는 KG 밖 JSON 파일로 저장하고 KG에는 메타데이터만 남긴다.
자세한 내용은 `reports/2026-12-22-day12.md`.

노드 타입 분리 (Day 17): OptimusKG `DIS`는 `Disease`, `EXP`는 `Exposure`로
매핑한다. 질병 자체(옴)와 임상형(일반/딱지옴), 일반 노출과 진드기 유래
요인(`MiteFactor`)을 같은 타입으로 접지 않는다. 자세한 내용은
`reports/2026-12-27-day17.md`.

## 현재 구조

- `scabies_kg/schema.py` — 노드/간선 타입, 온톨로지 순서 tier, 관측·증거·인과 간선 구분
- `scabies_kg/graph.py` — 인메모리 지식그래프, 인과 방향 검증, 경로 탐색(`find_paths`, 인과 간선만 따르는 `find_causal_paths`), JSON 내보내기
- `scabies_kg/sample_data.py` — 합성 예시 에피소드 (병원 데이터 아님)
- `scabies_kg/optimus_kg.py` — OptimusKG 키워드 부분그래프 추출과 커버리지 요약 (Day 2·4)
- `scabies_kg/panderm.py` — PanDerm 체크포인트 레지스트리, 준비 상태·추론 사전점검, 이미지 인코딩과 임베딩 저장 (Day 3·5·12)
- `scabies_kg/anchors.py` — 우리 옴 질병 노드와 OptimusKG 앵커 병합, 멱등 병합 (Day 6)
- `scabies_kg/csv_input.py` — 병원 메타데이터 CSV 표 스키마·검증, 관측 층 그래프 구축 (Day 7)
- `scabies_kg/burrow_geometry.py` — 굴 중심선 폴리라인 기하: 호 길이, 굴곡도, 전환 각도, 기록 길이 대조 (Day 8)
- `scabies_kg/ontology_mapping.py` + `mappings/ontology_mappings.csv` — HPO/UBERON/MONDO 매핑 표 검증·요약·적용, verified만 적용 (Day 9)
- `scabies_kg/metapath.py` — 메타패스 패턴, 후보 인과쌍 경로 순위화(근거 강도 × 방향 일관성), 직접 간선 제외 옵션 (Day 10)
- `scabies_kg/ols_lookup.py` — EBI OLS candidate ID 조회·분류, exact label만 승격 (Day 11); 수동 검토 변형 용어 재확인 `--ols-review` (Day 13)
- `examples/synthetic_csv/` — 합성 CSV 예시 (병원 데이터 아님)
- `main.py` — 실행 진입점 (합성 예시, `--anchored`, `--csv-dir`, `--optimuskg`, `--panderm-status`)
- `tests/` — 단위 테스트 (`python3 -m unittest discover -s tests -v`)
- `requirements-optional.txt` — 선택 의존성 (torch, optimuskg)
- `PROGRESS.md` — 매일 진행 기록과 다음 단계, `reports/` — 날짜별 보고

## 원칙

- 한 번에 다 만들지 않는다. 하루에 작은 단계 하나만 추가하고, 실행 결과와 함께 보고한다.
- 병원 임상 이미지는 비식별화와 IRB/데이터 협약 확인 전에는 사용하지 않는다. 그전까지는 합성 데이터와 공개 데이터만 쓴다.
- 관측(이미지에서 본 것)과 추론(인과 경로)을 코드 구조에서도 분리한다.
