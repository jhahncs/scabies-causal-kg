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

## 다음 단계 후보 (하루에 하나씩)
## Day 4 — 2026-12-14 (실제 OptimusKG 로드, 옴 커버리지 확인)
- `optimuskg` 클라이언트(1.0.0)를 별도 venv에 설치하고 실제 OptimusKG LCC를 받았다: 노드 191,737개, 간선 21,833,630개 (데이터셋 v3.2, 캐시는 저장소 밖 `~/workspace/research/causal-kg/data-cache/optimuskg`, GitHub에 올리지 않음).
- 발견 1: Harvard Dataverse가 클라이언트 기본 User-Agent(`python-requests`)에 HTTP 403을 반환한다. 설명형 User-Agent를 보내면 성공하므로, 다운로드 구간에만 헤더를 패치하는 `_dataverse_user_agent()`를 로더에 추가했다.
- 발견 2: 전체 테이블을 메모리에 올리면 이 환경에서 메모리 부족으로 죽는다. 로더를 lazy Polars 스캔으로 바꿔 키워드 후보 노드, 시드에 닿는 간선, 그 이웃 노드만 수집한다.
- 발견 3 (중요): OptimusKG에는 이름이 "scabies"인 질병(DIS) 노드가 없다. 이름이 맞는 시드는 표현형 `HP_6000899 Positive skin scabies test` 하나뿐이고, 1-hop 이웃은 부모 표현형 `HP_0430117 Positive skin infectious agent test` 하나다 (부분그래프 노드 2개, 간선 1개).
- 속성 어딘가에 scabies가 언급되는 노드는 시드와 분리해 보고한다: `CHEMBL1525 PERMETHRIN`(정의에 scabies 치료 언급), `CHEMBL3183440`(동의어 Crotamiton, "antiscabies"), `MONDO_0021201 skin infection`(설명에 기생충 감염 예시로 scabies 언급).
- 앵커 후보 확인: `MONDO_0004389 mite infestation`은 존재하고 1-hop에 유전자 4개(PTPRF, EGFLAM, IL31, IGHE), 부모 `parasitic ectoparasitic infectious disease`, 자식 `trombiculiasis`가 있다 (노드 7개, 간선 6개). 즉 우리 쪽에 옴 질병 노드를 직접 만들고 mite infestation·HP 표현형·치료제에 연결하는 설계가 필요하다.
- 코드: `inspect_keyword_subgraph()`/`inspect_from_rows()`/`summarize_coverage()` 추가, `main.py --optimuskg`가 시드·언급·부분그래프를 출력하고 `output/optimuskg_summary.json`을 저장한다. `--keyword` 기본값 중복 버그도 고쳤다.
- 실행: `OPTIMUSKG_CACHE_DIR=<캐시 경로> python3 main.py --optimuskg --keyword scabies` (optimuskg 설치 필요), 테스트 10개 통과.

- Day 5: PanDerm 가중치 공개 여부와 라이선스 확인, 체크포인트 로딩 코드 연결
- Day 6: OptimusKG 앵커 병합 — 우리 옴 질병 노드를 직접 만들어 `MONDO_0004389 mite infestation`, `HP_6000899` 표현형, 퍼메트린/크로타미톤에 연결하고 합성 이미지 에피소드와 병합 (Day 4 발견 반영)
- Day 7: CSV 입력 형식 정의 — 병원 메타데이터 명세와 맞춘 표 스키마, 샘플 CSV 읽기
- Day 8: 굴 자국 기하 표현 — 폴리라인 길이, 굴곡도 계산 함수와 테스트
- Day 9: 온톨로지 매핑 표 — HPO/UBERON/MONDO 용어 매핑 파일 구조
- Day 10: 메타패스 추출 — 후보 인과쌍에 대한 경로 후보 순위화 초안

## 규칙
- 매일 작은 단계 하나만 진행하고, 실행 방법·결과·다음 단계를 보고한다.
- 병원 데이터는 비식별화/IRB 확인 전 사용 금지. 합성/공개 데이터만 사용한다.
- OptimusKG 데이터 파일(`data/`, 클라이언트 캐시)은 GitHub에 올리지 않는다.
