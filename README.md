# 옴 이미지–인과 지식그래프 코드

논문을 바로 쓰기 전에, 매일 조금씩 실행 가능한 파이썬 코드를 쌓아가는 프로젝트다.

## 실행 방법 (Day 1)

외부 패키지 없이 Python 3.10 이상이면 된다.

```bash
cd ~/workspace/research/causal-kg/code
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

## 현재 구조

- `scabies_kg/schema.py` — 노드/간선 타입, 온톨로지 순서 tier
- `scabies_kg/graph.py` — 인메모리 지식그래프, 인과 방향 검증, 경로 탐색, JSON 내보내기
- `scabies_kg/sample_data.py` — 합성 예시 에피소드 (병원 데이터 아님)
- `main.py` — Day 1 실행 진입점
- `tests/test_graph.py` — 기본 테스트
- `PROGRESS.md` — 매일 진행 기록과 다음 단계

## 원칙

- 한 번에 다 만들지 않는다. 하루에 작은 단계 하나만 추가하고, 실행 결과와 함께 보고한다.
- 병원 임상 이미지는 비식별화와 IRB/데이터 협약 확인 전에는 사용하지 않는다. 그전까지는 합성 데이터와 공개 데이터만 쓴다.
- 관측(이미지에서 본 것)과 추론(인과 경로)을 코드 구조에서도 분리한다.
