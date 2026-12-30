# 옴 인과 지식그래프 열람기 (임상의용 연구 시제품)

> **연구용 시제품입니다. 임상 의사결정 도구가 아닙니다.**
> 이 앱은 저장소의 지식그래프와 그 인용 문헌이 말하는 내용을 보여줄 뿐이며, 진단이나 치료 권고가 아닙니다.
> 현재 그래프는 **합성 예시 데이터**(노드 18·간선 17)이고, 실제 환자 데이터는 쓰이지 않았습니다.

## 무엇을 할 수 있나

- **사진에 표시 (첫 화면)**: 병변 사진을 열고 마우스를 누른 채 병변 둘레를 자유곡선으로 그리거나(끝을 시작점 가까이 오면 닫힌 곡선) 짧게 눌러 점으로 표시한 뒤, 소견(구진, 굴 자국 등)과 신체 부위를 고르면 그 소견의 온톨로지 ID, 이름이 일치하는 그래프 노드, 그 노드로 이어지는 기전 경로와 PMID 근거를 보여줍니다. **자동 판독은 하지 않습니다**(판독 모델이 아직 없음). 사진은 브라우저 안에서만 쓰이고 업로드·저장되지 않으며, 실제 환자 사진은 IRB 승인 범위의 연구 목적으로만 씁니다. 그래프에 노드가 없는 소견(예: 결절)은 "근거 없음"으로 그대로 표시합니다. "인쇄용 요약" 버튼으로 표시와 근거를 한 장으로 인쇄하거나 PDF로 저장할 수 있고, 사진은 "요약에 사진 넣기"를 체크했을 때만 들어갑니다.
- **검색**: 피부 소견, 진드기 요인, 질병, 온톨로지 ID(예: `MONDO:0004525`)로 노드를 찾습니다.
- **기전 경로**: 소견(예: Papule with excoriation)을 고르면 그 소견으로 이어지는 기전 경로와 저장소의 메타패스 점수를 보여줍니다. 점수는 검증 우선순위 초안이며 인과 판정이 아닙니다.
- **간선별 근거**: 간선을 누르면 근거 라벨, PMID·DOI 유무, 문헌 점검 결과(논문 초안 본문을 그대로 옮김)와 인용 문헌의 PubMed·DOI 링크를 보여줍니다.
- **간선 종류 구분**: 기전(인과 가설), 증거(관측 → 원인 추정), 관측·기록, 연관(OptimusKG, 인과 아님)을 선 모양으로 구분하고, 문헌 점검에서 근거가 확인되지 않은 간선은 빨간 선으로 표시합니다.
- **근거 표 / 온톨로지 매핑 표**: 모든 간선과 16개 용어의 매핑 상태(verified/candidate)를 표로 봅니다.

## 실행

Python 3.10 이상만 있으면 됩니다(외부 패키지 없음). 저장소 루트에서:

```bash
python3 app/serve.py
```

브라우저에서 `http://127.0.0.1:8000/` 을 엽니다. 이 컴퓨터에서만 접속됩니다.

서버 없이 보려면 데이터만 만든 뒤 `app/index.html`을 브라우저로 직접 엽니다:

```bash
python3 app/build_data.py
```

## 웹에서 보기 (GitHub Pages)

`.github/workflows/pages.yml`이 main에 푸시될 때마다 `build_data.py`로 데이터를 만들고 화면 파일(`index.html`, `app.js`, `style.css`, `generated/`)만 GitHub Pages에 게시합니다. 주소: https://jhahncs.github.io/scabies-causal-kg/ (링크를 아는 누구나 볼 수 있음). 처음 한 번 저장소 Settings > Pages에서 Source를 "GitHub Actions"로 바꿔야 합니다.

## 데이터는 어디서 오나

`app/build_data.py`는 지식을 따로 갖고 있지 않습니다. 실행할 때마다 저장소에서 읽습니다.

| 화면 내용 | 출처 |
|---|---|
| 노드·간선 | `scabies_kg/`의 앵커 병합 그래프 (`python3 main.py --anchored`와 같음) |
| 온톨로지 ID | `mappings/ontology_mappings.csv`의 verified 행만 |
| 경로 점수 | `scabies_kg/metapath.py`의 `rank_candidate_paths` |
| 문헌 점검·참고문헌 | `paper/manuscript.md`의 해당 절 본문과 참고문헌 목록 (그대로 옮김) |

`app/edge_reviews.json`은 "어느 간선이 논문의 어느 절에서 점검됐는지"만 가리킵니다. 본문과 출처는 원고에서 읽습니다. 원고에 없는 절이나 그래프에 없는 간선을 가리키면 빌드가 실패합니다.

만들어진 `app/generated/`는 커밋하지 않습니다(저장소가 바뀌면 다시 빌드).

## 규칙

1. 저장소에 없는 간선, 주장, 출처를 이 앱에 추가하지 않는다.
2. 간선에 PMID·DOI가 없으면 "없음"이라고 표시한다. 채워 넣지 않는다.
3. 화면 상단의 연구용 시제품 안내와 합성 데이터 표시는 지우지 않는다.
4. 앱 작업은 `app/` 안에서만 한다. muse의 파일(`PROGRESS.md`, `reports/`, `scabies_kg/` 등)은 건드리지 않는다.

## 테스트

```bash
python3 -m unittest discover -s app/tests -v   # 데이터 빌드 검사 (외부 패키지 없음)
```

화면 동작 검사(선택, jsdom 필요, 저장소 의존성 아님):

```bash
python3 app/build_data.py
NODE_PATH=/path/to/node_modules node app/tests/dom_check.js
```

## 파일

- `index.html`, `app.js`, `style.css` — 화면 (외부 라이브러리·네트워크 호출 없음)
- `build_data.py` — 저장소에서 `generated/kg.js`, `generated/kg.json` 생성
- `serve.py` — 빌드 후 `127.0.0.1`에서 제공
- `edge_reviews.json` — 간선 ↔ 원고 문헌 점검 절 연결
- `PLAN.md` — 한 일과 다음 할 일 (매일 갱신)
