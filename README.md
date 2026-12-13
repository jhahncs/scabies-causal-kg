# 옴 이미지–인과 지식그래프 코드

논문을 바로 쓰기 전에, 매일 조금씩 실행 가능한 파이썬 코드를 쌓아가는 프로젝트다.

## 실행 방법 (Day 1)

외부 패키지 없이 Python 3.10 이상이면 된다.

```bash
cd ~/workspace/research/causal-kg/code
python3 main.py
python3 -m unittest discover -s tests -v
```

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
