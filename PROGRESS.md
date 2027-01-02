# 진행 기록

## Day 1 — 2026-12-13
- 프로젝트 구조 생성: `scabies_kg/` 패키지, `main.py`, `tests/`
- 스키마 정의: 노드 15종, 간선 14종, 온톨로지 순서 tier
- 인메모리 지식그래프 구현: 노드/간선 추가, 인과 방향 검증, BFS 경로 탐색, JSON 내보내기
- 합성 예시 에피소드 구축: 굴 자국 B001이 진드기 요인을 가리키는 인과 흔적 구조 포함
- 실행 확인: `python3 main.py`, `python3 -m unittest discover -s tests -v`
- GitHub 공개 저장소 `jhahncs/scabies-causal-kg`에 업로드 (Ahn 확인)

## Day 2 — 2026-12-13 (OptimusKG 반영, Ahn 정정 지시)
- Ahn 정정: PrimeKG가 아니라 OptimusKG를 기전 지식그래프의 기반으로 사용한다. 앞서 만든 PrimeKG 로더는 제거했다.
- OptimusKG는 PrimeKG의 후속 그래프로, 약 19만 노드와 약 2,180만 간선, 65개 자원과 18개 온톨로지를 통합한다. 데이터는 Harvard Dataverse(doi:10.7910/DVN/IYNGEV)에서 Parquet로 제공되고 `optimuskg` 파이썬 클라이언트로 받는다.
- `scabies_kg/optimus_kg.py` 추가: 키워드 시드 노드의 1-hop 부분그래프 추출, 역방향 중복 간선 제거, 클라이언트 지연 임포트
- OptimusKG 노드 라벨 코드를 우리 스키마로 매핑 (DIS→ClinicalForm, GEN→HostGene, PHE→VisualPhenotype, BPO/PWY→Pathway, ANA→BodySite, DRG→Treatment, EXP→MiteFactor)
- OptimusKG 간선은 인과가 아니라 연관이므로 `associated_with` + `evidence_type=optimuskg_association`으로 구분
- `main.py --optimuskg --keyword scabies` 실행 경로 추가 (실행 전 `pip install optimuskg` 필요)
- 행 dict 기반 로더 테스트 추가

## Day 3 — 2026-12-13 (PanDerm 반영, Ahn 지시)
- 파운데이션 모델로 PanDerm(Nature Medicine 2025, ViT-Large) 채택: 임상 이미지 인코더 역할
- `scabies_kg/panderm.py` 인터페이스 추가: torch 지연 임포트, 임베딩 요약 레코드, KG 이미지 노드에 메타데이터 부착 (원본 벡터는 KG 밖에 저장)
- 가중치/임베딩 파일을 `.gitignore`에 추가, `requirements-optional.txt` 분리
- 이 환경에는 torch/GPU가 없어 실제 추론은 가중치와 라이선스 확인 후 GPU 환경에서 연결 예정

## Day 4 — 2026-12-14 (실제 OptimusKG 로드, 옴 커버리지 확인)
- `optimuskg` 클라이언트(1.0.0)를 별도 venv에 설치하고 실제 OptimusKG LCC를 받았다: 노드 191,737개, 간선 21,833,630개 (데이터셋 v3.2, 캐시는 저장소 밖 `~/workspace/research/causal-kg/data-cache/optimuskg`, GitHub에 올리지 않음).
- 발견 1: Harvard Dataverse가 클라이언트 기본 User-Agent(`python-requests`)에 HTTP 403을 반환한다. 설명형 User-Agent를 보내면 성공하므로, 다운로드 구간에만 헤더를 패치하는 `_dataverse_user_agent()`를 로더에 추가했다.
- 발견 2: 전체 테이블을 메모리에 올리면 이 환경에서 메모리 부족으로 죽는다. 로더를 lazy Polars 스캔으로 바꿔 키워드 후보 노드, 시드에 닿는 간선, 그 이웃 노드만 수집한다.
- 발견 3 (중요): OptimusKG에는 이름이 "scabies"인 질병(DIS) 노드가 없다. 이름이 맞는 시드는 표현형 `HP_6000899 Positive skin scabies test` 하나뿐이고, 1-hop 이웃은 부모 표현형 `HP_0430117 Positive skin infectious agent test` 하나다 (부분그래프 노드 2개, 간선 1개).
- 속성 어딘가에 scabies가 언급되는 노드는 시드와 분리해 보고한다: `CHEMBL1525 PERMETHRIN`(정의에 scabies 치료 언급), `CHEMBL3183440`(동의어 Crotamiton, "antiscabies"), `MONDO_0021201 skin infection`(설명에 기생충 감염 예시로 scabies 언급).
- 앵커 후보 확인: `MONDO_0004389 mite infestation`은 존재하고 1-hop에 유전자 4개(PTPRF, EGFLAM, IL31, IGHE), 부모 `parasitic ectoparasitic infectious disease`, 자식 `trombiculiasis`가 있다 (노드 7개, 간선 6개). 즉 우리 쪽에 옴 질병 노드를 직접 만들고 mite infestation·HP 표현형·치료제에 연결하는 설계가 필요하다.
- 코드: `inspect_keyword_subgraph()`/`inspect_from_rows()`/`summarize_coverage()` 추가, `main.py --optimuskg`가 시드·언급·부분그래프를 출력하고 `output/optimuskg_summary.json`을 저장한다. `--keyword` 기본값 중복 버그도 고쳤다.
- 실행: `OPTIMUSKG_CACHE_DIR=<캐시 경로> python3 main.py --optimuskg --keyword scabies` (optimuskg 설치 필요), 테스트 10개 통과.

## Day 5 — 2026-12-15 (PanDerm 가중치·라이선스 확인, 체크포인트 로딩 연결)
- 확인 결과: PanDerm 사전학습 가중치는 공개돼 있다. 상류 저장소(https://github.com/SiyuanYan1/PanDerm) README가 Google Drive 링크로 논문 모델 ViT-L/16(`panderm_ll_data6_checkpoint-499.pth`)과 PanDerm_Base ViT-B/16(`panderm_bb_data6_checkpoint-499.pth`)을 제공한다. 별도 신청 절차는 없다.
- 라이선스: CC-BY-NC-ND 4.0, 출처 표시 조건의 비상업 학술 연구 전용. 따라서 가중치를 이 공개 저장소에 올리거나 재배포하지 않고, 상류 코드를 복사해 넣지 않으며, 파인튜닝한 파생 가중치를 공개하려면 별도 허가가 필요하다. 우리 래퍼 코드는 영향받지 않는다.
- 상류 사용법 확인(`classification/feature_extraction_and_umap.ipynb`): 상류 클론의 `classification/`에서 `from models import get_encoder`, `args.pretrained_checkpoint` 설정 후 `get_encoder(args, model_name="PanDerm_Large_LP")`, 특징 추출은 `model.forward_features(img_t, is_train=False)`, Large 임베딩은 1024차원.
- 코드: `scabies_kg/panderm.py`에 체크포인트 레지스트리(large/base, 파일명·상류 모델명·기대 차원), 순수 파이썬 `checkpoint_status()`(가중치/상류 클론 준비 상태와 라이선스 안내), 상류 `get_encoder`에 위임하는 실제 로딩과 `encode()`를 연결했다. Base 임베딩 차원은 실제 체크포인트로 아직 검증하지 않아 `None`으로 뒀다.
- 실행: `python3 main.py --panderm-status` (torch 없이 준비 상태 JSON 출력), 테스트 14개 통과. 가중치 다운로드와 실제 추론은 하지 않았다(이 환경에 torch/GPU 없음, 가중치는 저장소 밖에 둬야 함).
- Ahn 결정 필요: 실제 추론을 돌릴 GPU 환경과, Large(1024차원, 논문 모델) vs Base(작고 가벼움) 중 어느 체크포인트를 받을지. CC-BY-NC-ND 조건상 파생 가중치 공개는 제한되므로, 향후 코드/모델 공개 범위도 함께 확인이 필요하다.

## Day 6 — 2026-12-16 (OptimusKG 앵커 병합: 우리 옴 질병 노드)
- 시작 전 동기화: 원격 main에 2026-12-15 병합된 검토 보완 커밋(`85eca3a`, PR #1)이 로컬보다 앞서 있어, 원격 파일(인과 경로 분리 `find_causal_paths`, PanDerm 기록 수정, `tests/test_review_fixes.py` 등)을 먼저 로컬에 반영한 뒤 그 위에 작업했다. 동기화 후 테스트 25개 통과 확인.
- `scabies_kg/anchors.py` 추가: 우리 옴 질병 노드 `local:scabies`(ClinicalForm, `optimuskg_present=False`, 온톨로지 ID는 Day 9에서 검증 예정이라 `None`)를 만들고 Day 4에서 확인한 앵커 4개에 연결한다 — `MONDO_0004389 mite infestation`(`is_a_candidate`), `HP_6000899 Positive skin scabies test`(`has_phenotype_test`), `CHEMBL1525 PERMETHRIN`·`CHEMBL3183440 Crotamiton`(`treated_by`). 각 간선에 근거 종류(`evidence_type`)와 주의 메모를 남겼다.
- 앵커 간선은 전부 연관(`associated_with`)/`treated_by` 기록이며 인과 주장이 아니다. 약물 정의에 scabies가 언급된다는 것은 커버리지 증거일 뿐 효능 주장이 아니고, `HP_6000899`는 로더의 PHE 매핑상 VisualPhenotype이지만 이미지 관측이 아니라 검사 표현형임을 메모로 구분했다.
- 앵커 노드 ID는 로더 내부 형식(`optimuskg:<label>:<id>`)을 그대로 써서, 나중에 실제 OptimusKG 부분그래프와 병합해도 중복 노드가 생기지 않는다. 병합(`merge_scabies_anchor`)은 멱등하고, 이미 있는 OptimusKG 노드는 덮어쓰지 않고 재사용한다.
- 합성 에피소드와 병합: `FORM_ORDINARY -clinical_form_of-> local:scabies` 연결을 더해 굴 자국 관측에서 질병 노드와 치료제까지 연관 경로로 닿는다. 병합 결과 노드 18개, 간선 17개, 인과 방향 경고 없음. 메커니즘 전용 경로(`find_causal_paths`)로는 앵커 간선을 따라가지 않음을 테스트로 고정했다.
- 실행: `python3 main.py --anchored` (외부 패키지 불필요, `output/anchored_graph.json` 내보내기), 테스트 32개 통과 (신규 `tests/test_anchors.py` 7개).
- Ahn 결정 필요: 새로 생긴 결정 사항은 없다. Day 5의 PanDerm GPU 환경·Large/Base 체크포인트 결정은 여전히 열려 있다.

## Day 7 — 2026-12-17 (CSV 입력 형식 정의)
- 시작 전 확인: 원격 main head(`9f229ce`, Day 6)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). Claude 제안 백로그 1번(PROGRESS "다음 단계 후보" 제목 위치)을 오늘 정리했다. 나머지 백로그(2~8번)는 오늘 단계와 직접 닿지 않아 그대로 둔다.
- `scabies_kg/csv_input.py` 추가: 병원 메타데이터 명세가 아직 확정되지 않아, 설계 문서(`image-kg-design.md`) 기준으로 우리가 요청할 표 형식을 먼저 정의했다 — `episodes`/`images`/`burrow_tracks`/`lesions`/`treatments` 5개 표, ID 외래키 검증.
- 비식별 원칙을 코드로 강제: 시간은 `*_day_offset`(첫 기록일=0) 상대 일수만 허용하고, `patient_name`·`birth_date`·`captured_date` 같은 식별자/절대 날짜 컬럼이 있으면 로드 전체를 거부한다. 모르는 컬럼, 중복 ID, 끊긴 외래키, enum·범위(confidence/quality 0~1, itch 0~10) 오류도 한 번에 모아 보고한다. `file_name`은 basename만 허용하고 이미지 파일 자체는 저장소 밖에 둔다.
- 굴 자국 행에 `length_mm`/`length_px`/`scale_unknown` 정합성 검사와 중심선 `polyline_xy`("x,y;x,y") 파싱을 넣었다(Day 8 기하 계산의 입력).
- 로딩은 관측 층만 만든다: Episode–ClinicalImage–BurrowTrack/Lesion–BodySite와 기록된 임상형/경과/치료 라벨(`evidence_type=recorded_label`)까지만 연결하고, 인과·`indicates` 간선은 추론하지 않는다.
- 합성 예시 `examples/synthetic_csv/`(에피소드 2, 이미지 3, 굴 3, 병변 3, 치료 2; 병원 데이터 아님) 추가. 실행: `python3 main.py --csv-dir examples/synthetic_csv` → 노드 19개, 간선 18개, 인과 방향 경고 없음, `output/csv_graph.json` 내보내기. 테스트 39개 통과 (신규 `tests/test_csv_input.py` 7개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. 병원 메타데이터 명세가 오면 이 스키마와 대조해 조정하면 된다. Day 5의 PanDerm GPU 환경·Large/Base 결정은 여전히 열려 있다.

## Day 8 — 2026-12-18 (굴 자국 기하 표현)
- 시작 전 확인: 원격 main head(`5498fd2`, Day 7)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). Claude 제안 백로그 2~8번은 오늘 기하 단계와 직접 닿지 않아 반영하지 않고 그대로 둔다(2번 타입 결정, 3번 OptimusKG 간선 방향은 각 해당 단계에서 다룰 항목).
- `scabies_kg/burrow_geometry.py` 추가: 중심선 폴리라인에서 호 길이(px), 현(chord) 길이, 굴곡도(tortuosity=호/현, 직선이면 1), 경계상자 크기, 평균/최대 방향 전환 각도를 계산한다. 연속 중복점은 접고, 유한하지 않은 좌표·서로 다른 점 2개 미만은 거부한다. 닫힌 고리(현=0)는 굴곡도를 inf가 아니라 `None`으로 보고한다.
- mm 환산은 배율(`mm_per_px`, 촬영 기준자에서 온 값)이 주어질 때만 계산한다. 배율이 없으면 mm 값을 만들지 않는다(Day 7 `scale_unknown` 규칙 유지).
- CSV 로딩 연결: `polyline_xy`가 있는 굴 노드에 계산값(`computed_length_px`, `tortuosity` 등)을 붙이고, 기록된 `length_px`와 따로 둔다. 요약에 기록값 대비 비율과 10% 이내 여부를 넣는다 — 불일치는 오류로 막지 않고 비율로 드러낸다(폴리라인 좌표계가 축소 이미지 기준일 수 있기 때문).
- 합성 예시 정정: `SYN_B001` 기록 `length_px` 140이 폴리라인 계산값 82.5와 어긋나 있어 82.5로 고쳤다(합성 데이터 내부 정합성). `SYN_B002`는 계산 95.4 vs 기록 95로 일치, `SYN_B003`은 폴리라인이 없어 기하를 만들지 않는다.
- 기하 측정은 관측 층이다: 진드기 활동·경과 단계 추론은 하지 않는다.
- 실행: `python3 main.py --csv-dir examples/synthetic_csv` → SYN_B001 길이 82.5px·굴곡도 1.083, SYN_B002 길이 95.4px·굴곡도 1.004, 둘 다 기록값과 10% 이내. 테스트 46개 통과 (신규 `tests/test_burrow_geometry.py` 7개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. 병원 주석이 오면 폴리라인 좌표계(원본/축소)와 배율 기준자 유무를 명세에서 확인할 항목으로 남긴다.

## Day 9 — 2026-12-19 (온톨로지 매핑 표)
- 시작 전 확인: 원격 main head(`6becf03`, Day 8)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). 아래 Day 8 푸시 메모는 실제로는 푸시가 완료된 상태라 정리했다. Claude 제안 백로그 2~8번은 오늘 단계와 직접 닿지 않아 그대로 둔다.
- `mappings/ontology_mappings.csv` 추가: 로컬 용어 16개(MONDO 4·HP 8·UBERON 4) 매핑 표. 출처를 확인한 5개만 `verified`(`MONDO:0004389`, `HP:6000899`, `HP:0000989 Pruritus`, `UBERON:0000014 skin`, `UBERON:0002398 hand`), 나머지 11개는 `candidate`로 ID를 지어내지 않았다. 옴 자체의 MONDO ID는 여전히 미검증이라 비워 뒀다(Day 4 결과 유지).
- `scabies_kg/ontology_mapping.py`: 표 검증(CURIE·접두사·중복·verified 출처 필수), 요약(커버리지 0.312, 조회 필요 목록), `apply_mappings`(verified만 적용, 기존 ID 덮어쓰지 않음). 매핑은 의미 고정 기록일 뿐 인과 간선을 만들지 않는다.
- 실행: `python3 main.py --ontology-map` → 앵커 그래프 2개 노드에 ID 적용, `local:scabies`는 ID 없이 유지. 테스트 53개 통과 (신규 7개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. candidate 11개의 실제 ID 조회는 별도 단계로 나눈다.

## Day 10 — 2026-12-20 (메타패스 추출과 후보 경로 순위화)
- 시작 전 동기화: 보류됐던 Day 9 스냅샷을 먼저 푸시했다(원격 main `1930f4b`). 첫 시도는 서비스 재시작으로 중단, head 확인 후 한 번 재시도해 성공. 새 Claude PR·이슈 없음(PR #1만, 병합 완료; 열린 이슈 0개). 백로그 2~8번은 오늘 단계와 직접 닿지 않아 반영하지 않음(5번 노드 타입 제약은 메타패스 패턴 고정 시 함께 다룰 항목).
- `scabies_kg/metapath.py` 추가: 메타패스(노드 타입–간선 타입 패턴) 검증, 후보 인과쌍 기전 경로 순위화. 점수 = 간선 근거 강도 평균(literature 1.0, transcriptome_candidate 0.6, candidate 0.4, 근거 없음은 중립 0.5 + 개수 표시) × 방향 일관성(tier 역행 없는 단계 비율). 동점은 짧은 경로 우선.
- 관측·연관(`associated_with`)·증거(`indicates`) 간선은 메타패스에 넣을 수 없어 거부한다. `exclude_direct`로 직접 간선 경로를 빼고 매개 경로만 볼 수 있다(직접 간선 제거 절제 대비). 점수는 검증 우선순위 초안일 뿐 인과 판정이 아니다.
- 실행: `python3 main.py --metapath` → protease 경로 0.700, complement inhibitor 경로 1.000, IL17A 경로 0.550(근거 없는 간선 1개 표시), 굴 자국 B001은 기전 경로 0개. 테스트 60개 통과 (신규 7개).
- Ahn 결정 필요: Day 11 순서 — candidate 온톨로지 ID 실제 조회(OLS) vs PanDerm Large 실제 추론(GPU 서버).

## Day 11 — 2026-12-21 (candidate 온톨로지 ID 실제 조회, EBI OLS)
- 시작 전 확인: 원격 main head(`ff8a65a`, Day 10)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). 백로그 2~8번은 오늘 단계와 직접 닿지 않아 그대로 둔다. Day 10의 두 후보 중 이 환경에서 실행 가능한 OLS 조회를 먼저 하고, PanDerm Large 추론은 GPU 서버 준비가 필요해 다음 후보로 남겼다.
- `scabies_kg/ols_lookup.py` 추가: EBI OLS4 검색 API(표준 라이브러리만)로 candidate 11개를 조회해 exact label / exact synonym / no exact match로 분류. OLS `exact=true`는 토큰 일치라 라벨 일치를 로컬에서 재검증하고, 복사본(`is_defining_ontology=false`)은 제외한다.
- exact label 3건만 verified 승격: `scabies`→MONDO:0004525(OptimusKG에는 없지만 MONDO에는 있다; `local:scabies`에 `local_term`을 붙여 실제 적용), `papule`→HP:0200034, `interdigital space`→UBERON:0036252(기존 broad 제안 대체). 커버리지 5/16→8/16(0.500), 앵커 그래프 적용 2→4개 노드.
- `back`은 UBERON:0001137 dorsum의 동의어 일치뿐이라 candidate 유지(범위 판단 필요). 나머지 7개(ordinary/crusted scabies, nodule, crust, excoriation, vesicle, burrow track)는 exact 일치가 없어 candidate 유지, 조회 사실을 기록. ID를 지어내지 않았다.
- 실행: `python3 main.py --ols-lookup`(네트워크), `python3 main.py --ontology-map`. 테스트 68개 통과 (신규 8개).
- Ahn 결정 필요: `back`→dorsum 동의어 매핑 verified 여부, Day 12 순서(PanDerm 실제 추론 vs candidate 수동 검토).

## Day 12 — 2026-12-22 (PanDerm Large 추론 연결)
- 시작 전 확인: 원격 main head(`29e478c`, Day 11)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). Ahn 결정(2026-12-21)대로 PanDerm Large 추론 연결을 오늘 단계로 했다. Claude 백로그 6번(임베딩 저장 형식·위치)과 7번(forward_features 출력 형태)이 오늘 단계와 직접 닿아 함께 다뤘고, 나머지 2~5·8번은 그대로 둔다.
- 정직한 한계: 이 실행 환경에는 torch·GPU·체크포인트·상류 클론이 없어 실제 Large 추론은 여기서 돌리지 못했다. 대신 GPU 서버(A100 80GB 2장)에서 바로 실행되는 연결을 완성하고, 막힌 지점을 이름으로 드러내는 사전점검을 넣었다. 실제 추론 1회(합성/공개 이미지)는 GPU 서버에서 체크포인트를 받은 뒤 확인해야 한다.
- `scabies_kg/panderm.py`: `inference_preflight()`(torch/Pillow/CUDA/체크포인트/상류 클론을 따로 점검, blocker 목록 반환), `pool_features()`(풀링 벡터 `[1024]`/`[1,1024]`와 토큰 시퀀스 `[1,tokens,1024]`→CLS 토큰을 모두 처리하고 사용한 pooling을 기록에 남김 — 백로그 7번, 실제 형태는 GPU 첫 실행에서 pooling 값으로 확인), `save_embedding()`/`load_embedding()`(원본 벡터는 KG 밖 JSON 파일로, 출처 헤더 포함 — 백로그 6번; 임상 이미지 임베딩은 파생 임상 데이터라 저장소 밖에 둠), `encode_with_vector()`(인코딩+선택 저장, `storage_path` 채움).
- 실행: `python3 main.py --panderm-preflight` → 이 환경에서는 blocker 3개(torch 없음, 체크포인트 없음, 상류 클론 없음)를 출력. `python3 main.py --panderm-encode IMAGE --checkpoint PATH --upstream-repo PATH --embedding-out output/embeddings/IMAGE.json`는 준비 안 됐으면 blocker를 출력하고 종료 코드 2, GPU 서버에서 준비되면 1024차원·L2 norm·pooling을 출력한다.
- 테스트 74개 통과 (신규 `tests/test_panderm_inference.py` 6개: pooling 형태, preflight blocker, 임베딩 JSON 왕복, 가짜 상류로 encode+저장).
- Ahn 결정 필요: GPU 서버에서 체크포인트(`panderm_ll_data6_checkpoint-499.pth`, CC-BY-NC-ND 4.0, 저장소 밖 보관)와 상류 클론을 준비해 합성/공개 이미지로 첫 추론을 돌릴지, 아니면 서버 접속 정보를 주면 다음 단계에서 직접 확인할지. `back`→UBERON:0001137 verified 여부는 여전히 미결.

## Day 13 — 2026-12-23 (candidate 온톨로지 수동 검토)
- 시작 전 확인: 원격 main head(`2ae114e`, Day 12)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). 백로그 2~5·8번은 오늘 단계와 직접 닿지 않아 그대로 둔다. GPU 서버 접근 방식이 아직 정해지지 않아 PanDerm 실제 추론 대신 candidate 수동 검토를 했다.
- Day 11 exact 조회에서 못 찾은 candidate를 변형 용어로 재조회하고 정의를 읽어 판단: HPO는 피부 병변에 "Skin …" 접두사를, MONDO는 딱지옴을 "Norwegian scabies"로 부른다.
- 5건 verified 승격(커버리지 8/16→13/16, 0.812): `burrow track`→HP:6000960 Serpiginous burrow(정의에 "characteristic of scabies" 명시, narrow), `crusted scabies`→MONDO:0001951 Norwegian scabies(narrow), `nodule`→HP:0200036 Skin nodule(narrow), `vesicle`→HP:0200037 Skin vesicle(narrow), `crust`→HP:0020012 Crusted skin lesions(broad).
- 승격 안 함(사유를 표에 기록): `ordinary scabies`는 MONDO 하위 분류 없음(scabies+로컬 라벨 유지), `excoriation`은 HPO 병변 용어 없음(HP:0012166 Skin-picking은 행동이라 사용 금지), `back`은 동의어 일치뿐이라 Ahn 결정 대기로 candidate 유지.
- 코드: `ols_lookup.REVIEWED_VARIANTS`/`lookup_reviewed_variants()` 추가, `python3 main.py --ols-review`로 변형 용어 exact 일치를 재확인(5건 OK). 테스트 79개 통과 (신규 5개).
- Ahn 결정 필요: `back`→UBERON:0001137 verified 여부, GPU 서버 접근 방식(정책·sudo) 확정 시 PanDerm 실제 추론.
- 2026-12-23 Ahn 결정: `back`→UBERON:0001137 dorsum verified 승격(동의어 매핑 승인). 커버리지 13/16→14/16(0.875), candidate는 ordinary scabies·excoriation 2건만 남음.

## Day 14 — 2026-12-24 (간선 타입별 노드 타입 소프트 검사, Claude 백로그 5번)
- 시작 전 확인: 원격 main head(`7bbc55f`, back verified)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). GPU 서버 접근 방식이 아직 정해지지 않아 PanDerm 실제 추론 대신 백로그 5번을 했다. 나머지 백로그 2~4·8번은 그대로 둔다.
- `scabies_kg/schema.py`에 `EDGE_TYPE_CONSTRAINTS` 추가: 간선 타입 15종 전부에 허용 출발·도착 노드 타입을 명시(예: `disrupts`는 MiteFactor→SkinBarrier, `indicates`는 관측 노드→MiteFactor, `precedes`는 DiseaseCourseStage→DiseaseCourseStage). CSV 기록 라벨을 위해 `consistent_with`/`treated_by`는 Episode 출발을 허용한다.
- `associated_with`는 제약 없음으로 명시: OptimusKG 연관은 매핑된 모든 노드 타입에 걸쳐 있고, DIS/EXP 매핑이 넓다는 백로그 2번이 아직 열려 있어 여기서 좁히면 실제 연관 간선이 거짓 경고를 낸다.
- `KnowledgeGraph.validate_edge_types()` 추가: 위반 시 사람이 읽는 경고만 반환하고 `add_edge`는 거부하지 않는다(소프트 검사). 기존 tier 방향 검사(`validate_causal_direction`)와 상호 보완 — 뒤집힌 `disrupts`는 타입만으로 잡힌다.
- 실행: `python3 main.py --validate-types` → 합성(노드 13·간선 12)·앵커 병합(18·17)·합성 CSV(19·18) 그래프 모두 타입 경고 0개, 일부러 뒤집은 `disrupts` 예시는 경고 2개. 테스트 86개 통과 (신규 `tests/test_edge_type_constraints.py` 7개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. GPU 서버 접근 방식(정책·sudo) 확정 시 PanDerm 실제 추론이 다음 우선 후보로 남아 있다.

## Day 15 — 2026-12-25 (GitHub Actions 테스트 자동 실행, Claude 백로그 8번)
- 시작 전 확인: 원격 main head(`aca4e4b`, Day 14)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). GPU 서버 접근 방식이 아직 정해지지 않아 PanDerm 실제 추론 대신 백로그 8번을 했다. 나머지 백로그 2~4번은 그대로 둔다.
- `.github/workflows/tests.yml` 추가: main 푸시·PR마다 Python 3.10~3.13 매트릭스에서 바이트컴파일, 단위 테스트 전체, 합성 스모크 6종(main, --validate-types, --anchored, --csv-dir, --ontology-map, --metapath) 실행. 선택 의존성 설치·네트워크 단계 없음, 권한 `contents: read`.
- `tests/test_workflow.py` 추가: 매트릭스 버전·unittest 단계·읽기 전용 권한 유지와 선택 의존성/네트워크 단계 유입 방지를 텍스트 수준으로 고정(YAML 의존성 없음).
- 로컬은 Python 3.12.3뿐이라 3.10~3.13 호환성은 CI 첫 실행에서 처음 검증된다. 코드에 3.11+ 전용 문법은 없음을 확인했다.
- 실행: `python3 main.py`, `python3 -m unittest discover -s tests -v` → 테스트 90개 통과 (신규 4개). CI 결과는 저장소 Actions 탭에서 확인.
- Ahn 결정 필요: 새로 생긴 결정은 없다. GPU 서버 접근 방식(정책·sudo) 확정 시 PanDerm 실제 추론이 다음 우선 후보로 남아 있다.

## Day 16 — 2026-12-26 (OptimusKG 로더 undirected 열 반영, Claude 백로그 3번)
- 시작 전 확인: 원격 main head(`d5a67ca`, 합성 이미지 스크립트)가 로컬과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). GPU 서버 접근 방식이 아직 정해지지 않아 PanDerm 실제 추론 대신 백로그 3번을 했다. 나머지 백로그 2·4번은 그대로 둔다.
- 실제 데이터 개수 비교(LCC v3.2): 간선 21,833,630개 중 undirected=true 19,495,372개(89.3%), false 2,338,258개(10.7%). 방향 간선에 PARENT 계층이 포함돼 역방향 병합 시 계층 방향이 사라지므로 열을 반영하기로 했다.
- `scabies_kg/optimus_kg.py`: 중복 제거가 `undirected` 열을 존중(무방향은 순서 없는 쌍, 방향 간선은 역방향도 별도 유지), 간선 속성에 `optimuskg_undirected` 기록, 열 없는 행은 기존 처리 유지. 요약 `subgraph.extraction`에 유지(방향/무방향)·중복 제거·버려진 간선(MFN/CCO 라벨별, 없는 노드, 자기 루프) 수를 기록하고 `main.py --optimuskg`에도 표시.
- 실제 캐시 검증: scabies 노드 2·간선 1(방향 PARENT), mite infestation 노드 7·간선 6(무방향 4·방향 PARENT 2, 부모→자식), 버려진 간선 0. 테스트 95개 통과 (신규 5개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. GPU 서버 접근 방식 확정 시 PanDerm 실제 추론이 다음 우선 후보로 남아 있다.

## Day 17 — 2026-12-27 (Disease/Exposure 타입 분리, Claude 백로그 2번)
- 시작 전 확인: 원격 main head(`9ce7b0f`, Day 16)가 동기화 기록과 일치하고, 새 Claude PR·이슈는 없었다(PR #1만, 병합 완료; 열린 이슈 0개). GPU 서버 접근 방식이 아직 정해지지 않아 PanDerm 실제 추론 대신 백로그 2번을 했다. 나머지 백로그는 4번(시간 축 위치)과 7번의 실제 체크포인트 확인만 남는다.
- 스키마에 `Disease`·`Exposure` 노드 타입을 추가하고 OptimusKG 매핑을 `DIS→Disease`, `EXP→Exposure`로 바꿨다. 질병 자체(옴)와 임상형(일반/딱지옴), 일반 노출과 진드기 유래 요인(`MiteFactor`)을 같은 타입으로 접지 않기 위해서다. `local:scabies`와 온톨로지 표의 scabies·mite infestation 행도 `Disease`로 옮기고, ordinary/crusted scabies는 `ClinicalForm`으로 남겼다.
- 간선 타입 소프트 검사도 분리 의미에 맞췄다: `disrupts`/`modulates` 출발과 `indicates` 도착은 여전히 `MiteFactor`만 허용해 일반 `Exposure`가 기전 노드로 둔갑하지 못하고, `Disease`는 `treated_by` 출발·`consistent_with`/`causes` 도착을 허용한다. `associated_with`는 연관 간선이라 계속 무제약이다.
- 실제 OptimusKG LCC v3.2 캐시로 확인: DIS 36,740개·EXP 875개가 분리 대상이고, `mite infestation` 부분그래프는 노드 7·간선 6(Disease 3·HostGene 4), `scabies`는 기존대로 VisualPhenotype 2·간선 1이다. 클라이언트 경유 실행은 Dataverse 메타데이터 403으로 막혀 캐시 Parquet를 직접 읽어 검증했다(데이터 파일은 저장소 밖에 그대로 둠).
- 실행: `python3 main.py --anchored` → `local:scabies (Disease)`, `mite infestation (Disease)`, `Ordinary scabies (ClinicalForm) -clinical_form_of-> Scabies (Disease)`, 노드 18·간선 17, 경고 없음. 테스트 101개 통과 (신규 `tests/test_node_type_separation.py` 6개).
- Ahn 결정 필요: 새로 생긴 결정은 없다. GPU 서버 접근 방식 확정 시 PanDerm 실제 추론이 다음 우선 후보로 남아 있다.

## Day 18 — 2026-12-28 (시간 축 위치 분리, Claude 백로그 4번)
- 시작 전 동기화: 원격 main이 `cfa06fc`로 앞서 있어 PR #4(검토 보완: CI 워크플로 복구, CSV 로더 검증 강화, 노드 ID 헬퍼 공유) 변경 파일 6개를 로컬에 먼저 반영했다(테스트 112개 통과). PR #2 논문 초안은 Ahn이 병합한 상태로 둔다. PR #5(Th17 근거 정리)·PR #6(연구 열람기)은 열려 있어 반영하지 않았고 병합은 Ahn 결정이다. 열린 이슈 0개.
- 시간 축 의미를 분리했다: 노드 `phase`는 반응이 나타나는 시기, 간선 `time_phase`는 효과가 작용하는 시기. 보체 억제제 `time_phase=early` → Th17 `phase=late`는 모순이 아니라 시간 지연이다.
- `schema.TIME_PHASES=("early","late")`와 `KnowledgeGraph.validate_time_phases()` 소프트 검사 추가: 모르는 값, 비인과 간선의 time_phase, 도착 phase보다 늦은 효과, 출발 phase보다 이른 효과를 경고한다.
- 실행: `python3 main.py --validate-time` → 합성·앵커·CSV 그래프 모두 경고 0개, 어긋난 예시 경고 2개. 테스트 119개 통과 (신규 7개). Claude 백로그는 7번(PanDerm 실제 출력 형태, GPU 결과 대기)만 남았다.
- Ahn 결정 필요: PR #5·#6 병합 여부, GPU 서버 실행 결과 전달.

## Day 19 — 2026-12-29 (PR #5 병합 후속 정리, 깨진 테스트 복구)
- 시작 전 동기화: 원격 main `d0b2856`. Day 18 이후 PR #5(Th17 근거)·#6(열람기)·#7(Pages)·#8(사진 표시)·#9(방글이 계정 구조, 병합 `3440c52`)·#10(자유곡선)이 모두 병합됐고 열린 PR·이슈 0개. 코드 파일 4개(main.py, metapath.py, sample_data.py, test_anchors.py)를 원격에서 받아 반영했다. app/·paper/는 로컬에 받지 않았고 PR 브랜치를 main에서 따므로 원격 파일은 유지된다.
- 발견: PR #5가 SsAK-1 노드·간선 추가와 보체 억제제→Th17 `unverified` 강등을 했지만 옛 기대값 테스트 2개(test_graph 노드 13·간선 12, test_metapath 보체 경로 1.000)를 갱신하지 않아 병합된 main에서 테스트가 실패 중이었다.
- 수정: 노드 14·간선 13, 보체 경로 0.600으로 고치고 아르기닌 키나아제 경로 1.000과 순서(보체 < protease 0.700 < 아르기닌)를 고정. 근거 출처 테스트 1개 추가(PMID 36451837 supported_in_vitro, PMID 25730203 association_only, 보체 간선은 unverified이고 source_pmid 없음).
- 실행: `python3 main.py` → nodes=14, edges=13. `python3 main.py --metapath` → 0.700/0.600/1.000/0.550. 테스트 120개 통과 (신규 1개).
- Ahn 결정 필요: 이 PR 병합 여부. GPU 서버 실행 결과는 여전히 대기 중.

## Day 20 — 2026-12-30 (열람기 데이터 후속 점검)
- 시작 전 확인: 원격 main `d0b2856` 그대로, 새 Claude PR·이슈 없음(열린 PR·이슈 0개). Day 19 PR이 원격에 없어 그 변경이 로컬에만 남아 있음을 확인하고 오늘 PR에 함께 포함했다.
- 원격 `app/`·`paper/manuscript.md`를 받아 빌드 확인: `python3 app/build_data.py` → 노드 19·간선 18, 기전 경로 11개, PMID/DOI 간선 2개. 열람기 데이터는 PR #5 병합 후 그래프를 그대로 반영한다.
- 낡은 표기 수정: `app/README.md`·`app/index.html` 개수 18·17→19·18, `app/PLAN.md` 현재 사실(PMID 없음·보체 경로 1.000)을 병합 후 상태로 갱신. 앱 테스트에 개수·PMID 2개·보체 0.600<아르기닌 1.000 고정 테스트 추가(앱 15개, 본체 120개 통과).
- Ahn 결정 필요: 이 PR 병합 여부(Day 19 포함). GPU 결과 대기 중.

## Day 21 — 2026-12-31 (합성 CSV 그래프를 열람기 두 번째 데이터셋으로, 데이터 쪽)
- 시작 전 확인: 원격 main `d0b2856` 그대로. 새 Claude PR #12(표시한 병변 인쇄용 요약, app/PLAN.md 다음 할 일 0번)가 열려 있고 방글이 PR #11(Day 19–20)도 아직 병합 전이다. 열린 이슈 0개. PR #12 요약을 `claude-analysis/2026-12-31-pr12-print-summary.md`에 저장했다. 병합 전이라 코드는 반영하지 않았고, 오늘 작업은 PR #11·#12가 건드리는 app.js/index.html을 피해서 골랐다. Claude 백로그는 7번(PanDerm 실제 출력 형태, GPU 결과 대기)만 남았다.
- `app/build_data.py`: 노드/간선 직렬화를 `serialize_nodes`/`serialize_edges`로 분리하고, 합성 CSV 그래프(`load_csv_dir(examples/synthetic_csv)`)를 `synthetic_csv` 두 번째 데이터셋으로 생성 데이터에 추가했다. 노드 19·간선 18, 전부 관측 간선, 인과 간선 0이라 기전 경로는 빈 목록으로 명시한다(관측과 추론 분리 유지). 굴 자국 기하는 노드 속성(`computed_length_px`·`tortuosity` 등)과 `burrow_geometry` 요약에 실린다. 폴리라인 없는 SYN_B003은 기하를 만들지 않는다.
- 화면에서 데이터셋을 고르는 UI와 노드 상세 기하 표시는 아직 없다. PR #11·#12 병합 뒤 다음 단계로 한다.
- 실행: `python3 app/build_data.py` → 기존 노드 19·간선 18·기전 경로 11·PMID 간선 2개에 `synthetic_csv nodes=19, edges=18, burrow geometry=2` 추가. `python3 main.py` → 노드 14·간선 13. 본체 테스트 120개, 앱 테스트 17개(신규 2개) 통과.
- Ahn 결정 필요: PR #11·#12 병합 여부. GPU 서버 실행 결과는 여전히 대기 중.

## Day 22 — 2027-01-01 (열람기 데이터셋 선택 UI + 굴 기하 표시)
- 시작 전 동기화: 원격 main `e85238a` — PR #11(Day 19–20)·#12(Claude 인쇄용 요약·표시 비교 표)·#13(Day 21)이 모두 병합됐고 열린 PR·이슈 0개. PR #12가 바꾼 app 파일 7개를 원격에서 받아 로컬에 반영한 뒤 작업했다. 새 Claude 분석은 PR #12뿐이며 이미 요약이 저장돼 있다. 백로그는 7번(PanDerm 실제 출력 형태, GPU 결과 대기)만 남았다.
- `app/index.html`/`app/app.js`: 그래프 탭 사이드바에 데이터셋 선택(앵커 병합 그래프 / 합성 CSV 관측 그래프)을 추가했다. 합성 CSV 쪽은 전부 관측·기록 간선이고 인과 간선 0개라 기전 경로가 없음을 화면에 명시한다. 사진 표시·인쇄용 요약·온톨로지 표는 앵커 그래프 기준 그대로다(사진 소견 연결이 앵커 노드를 가리키기 때문).
- 굴 자국 노드 상세에 기하 표를 표시한다: 계산 길이(기록값·비율·10% 이내 여부), 굴곡도, 현 길이, 경계상자, 방향 전환 각도. 배율 기준자가 없어 mm로 환산하지 않고, 진드기 활동·경과 단계는 추론하지 않는다고 적었다. 폴리라인 없는 SYN_B003은 기하 표가 없다.
- 데이터셋 전환 시 그래프를 다시 그리면서 이전 그림이 남던 문제를 함께 고쳤다(svg 비우기).
- 실행: `python3 app/build_data.py` → 노드 19·간선 18·기전 경로 11·PMID 간선 2개, synthetic_csv 노드 19·간선 18·굴 기하 2. 본체 테스트 120개, 앱 테스트 18개(신규 1개) 통과. jsdom 화면 검사(기존 dom_check + 전환·기하 확인) 통과 — SYN_B001 상세에 82.511px·굴곡도 1.083 표시 확인.
- Ahn 결정 필요: 이 PR 병합 여부. GPU 서버 실행 결과는 여전히 대기 중이다.

## Day 23 — 2027-01-02 (경로 비교 데이터·CLI, app/PLAN.md 3번)
- 시작 전 확인: 원격 main `97b3ee0`(PR #14 Day 22 병합). 새 Claude PR #15(지역 옴 노드 §4.1 설명 + 데이터셋 전환 링크 오류 수정)가 열려 있다 — PLAN 2번의 노드 상세 쪽 구현이라 오늘 계획과 겹쳐, 요약을 `claude-analysis/2027-01-01-pr15-node-note.md`에 저장하고 병합 전 코드는 반영하지 않았다. 열린 이슈 0개. 백로그는 7번(PanDerm 실제 출력 형태, GPU 결과 대기)만 남았다.
- 오늘 단계는 PR #15가 건드리는 `app/app.js`·`app/build_data.py`·`app/PLAN.md`를 피하려고 PLAN 3번(경로 비교)의 코어 데이터·CLI 쪽으로 골랐다. 열람기 화면 표시는 PR #15 병합 뒤에 붙인다.
- `scabies_kg/metapath.py`에 `compare_paths_to(kg, target, sources)` 추가: 같은 소견으로 가는 기전 경로를 출발점이 달라도 한 순위로 놓고, 간선별 근거 라벨(`evidence_type`·`evidence_status`)과 출처 유무(PMID/DOI)를 나란히 담는다. 없는 근거·출처는 `None`으로 남겨 지어내지 않고, 관측·연관 간선은 인과 경로만 모으므로 들어오지 않는다. 모르는 노드는 거부한다.
- 실행: `python3 main.py --compare-paths` → 구진(PHENO_PAPULE) 경로 4개가 아르기닌 키나아제 1.000(출처 2/2) > protease 0.700(출처 0/2) > 보체 억제제 0.600(unverified 간선 1개 표시) > IL17A 0.550(근거 미기록 1개) 순으로 나오고, B001은 행이 없다. 본체 테스트 125개(신규 5개), 앱 테스트 18개 통과.
- Ahn 결정 필요: PR #15와 이 PR 병합 여부. GPU 서버 실행 결과는 여전히 대기 중이다.

## 다음 단계 후보 (하루에 하나씩)
- Day 24: GPU 결과 도착 시 PanDerm Large 실제 추론 검증(pooling·차원, 백로그 7번). 그 전에는 PR #15 병합 뒤 열람기에 경로 비교 표 표시(PLAN 3번 화면 쪽), 또는 안내 탭에 OptimusKG 커버리지 음성 결과 표시(PLAN 2번 남은 쪽).

## 규칙
- 매일 작은 단계 하나만 진행하고, 실행 방법·결과·다음 단계를 보고한다.
- 병원 데이터는 비식별화/IRB 확인 전 사용 금지. 합성/공개 데이터만 사용한다.
- OptimusKG 데이터 파일(`data/`, 클라이언트 캐시)은 GitHub에 올리지 않는다.

- 2026-12-17 Ahn 확인: GPU 서버에 A100 80GB 2장 장착. PanDerm Large 추론·파인튜닝 환경으로 사용 가능.
- Day 8 푸시는 완료됐다: 원격 main `6becf03`(2026-12-18), 동기화 기록 갱신됨. (승인 시간 초과 메모는 Day 9에 정리)

- Day 9 푸시는 2026-12-20에 완료됐다: 원격 main `1930f4b`, 동기화 기록 갱신됨.

- 2026-12-21 Ahn 결정: Day 12는 PanDerm Large 추론 연결. (back→UBERON:0001137 verified 여부는 미결)

- 2026-12-25 Ahn 요청: 합성 이미지 파일 실제 생성. `examples/make_synthetic_images.py`로 `syn_i001~003.jpg`(512x512, SYNTHETIC 표시, 굴 자국은 polyline_xy 4배 확대) 생성해 `examples/synthetic_csv/images/`에 둠. 임상 이미지 아님, PanDerm 추론 경로 점검용. jpg는 바이너리라 GitHub 푸시 제외, 스크립트만 푸시.
- 2026-12-27 Ahn 지시: GPU 서버는 Ahn이 직접 실행하고 결과를 전달하는 구조로 확정(Tailscale 직접 접속 안 함). `gpu_handoff/run_on_gpu.py`+`README.md` 추가: 환경 점검·단위 테스트·PanDerm preflight·합성 이미지 인코딩을 한 번에 실행해 `gpu_result_*/result.md`(붙여넣기용 요약, 민감정보·벡터 제외)와 result.json 생성. 로컬 검증 완료(torch 없음 환경에서 막힌 항목 기록하고 정상 종료, 테스트 101개 OK).
- 2026-12-28 Ahn 지시: 방글이 기여를 Claude처럼 별도 계정 PR로. 전용 계정 `jhahncs-muse`를 만들어 저장소 collaborator로 추가하고 Muse에 연결함. 이후 옴 코드 작업은 `jhahncs-muse` 명의 브랜치+PR로 올리고 Ahn이 검토·병합한다.
