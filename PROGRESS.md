# 진행 기록

## Day 1 — 2026-12-13
- 프로젝트 구조 생성: `scabies_kg/` 패키지, `main.py`, `tests/`
- 스키마 정의: 노드 15종, 간선 14종, 온톨로지 순서 tier
- 인메모리 지식그래프 구현: 노드/간선 추가, 인과 방향 검증, BFS 경로 탐색, JSON 내보내기
- 합성 예시 에피소드 구축: 굴 자국 B001이 진드기 요인을 가리키는 인과 흔적 구조 포함
- 실행 확인: `python3 main.py`, `python3 -m unittest discover -s tests -v`
- GitHub 공개 저장소 `jhahncs/scabies-causal-kg`에 업로드 (Ahn 확인)

## Day 2 — 2026-12-13 (PrimeKG 반영, Ahn 지시)
- PrimeKG를 기전 지식그래프의 기반으로 채택
- `scabies_kg/primekg.py` 추가: 약 982MB인 `kg.csv`를 스트리밍으로 읽어 키워드 시드 노드의 1-hop 부분그래프 추출, 역방향 중복 간선 제거
- PrimeKG 노드 타입을 우리 스키마로 매핑 (disease→ClinicalForm, gene/protein→HostGene, effect/phenotype→VisualPhenotype, pathway/biological_process→Pathway, anatomy→BodySite, drug→Treatment, exposure→MiteFactor)
- PrimeKG 간선은 인과가 아니라 연관이므로 `associated_with` + `evidence_type=primekg_association`으로 구분
- `main.py --primekg data/primekg/kg.csv --keyword scabies` 실행 경로 추가
- 미니 PrimeKG CSV 픽스처로 로더 테스트 추가

## Day 3 — 2026-12-13 (PanDerm 반영, Ahn 지시)
- 파운데이션 모델로 PanDerm(Nature Medicine 2025, ViT-Large) 채택: 임상 이미지 인코더 역할
- `scabies_kg/panderm.py` 인터페이스 추가: torch 지연 임포트, 임베딩 요약 레코드, KG 이미지 노드에 메타데이터 부착 (원본 벡터는 KG 밖에 저장)
- 가중치/임베딩 파일을 `.gitignore`에 추가, `requirements-optional.txt` 분리
- 이 환경에는 torch/GPU가 없어 실제 추론은 가중치와 라이선스 확인 후 GPU 환경에서 연결 예정

## 다음 단계 후보 (하루에 하나씩)
- Day 4: 실제 PrimeKG `kg.csv` 다운로드 후 옴(scabies) 노드와 1-hop 이웃 확인, 결과 요약 저장
- Day 5: PanDerm 가중치 공개 여부와 라이선스 확인, 체크포인트 로딩 코드 연결
- Day 6: PrimeKG 부분그래프와 합성 이미지 에피소드 병합 — 굴 자국 표현형을 PrimeKG 표현형 노드에 연결
- Day 7: CSV 입력 형식 정의 — 병원 메타데이터 명세와 맞춘 표 스키마, 샘플 CSV 읽기
- Day 8: 굴 자국 기하 표현 — 폴리라인 길이, 굴곡도 계산 함수와 테스트
- Day 9: 온톨로지 매핑 표 — HPO/UBERON/MONDO 용어 매핑 파일 구조
- Day 10: 메타패스 추출 — 후보 인과쌍에 대한 경로 후보 순위화 초안

## 규칙
- 매일 작은 단계 하나만 진행하고, 실행 방법·결과·다음 단계를 보고한다.
- 병원 데이터는 비식별화/IRB 확인 전 사용 금지. 합성/공개 데이터만 사용한다.
- PrimeKG 데이터 파일(`data/`)은 GitHub에 올리지 않는다.
