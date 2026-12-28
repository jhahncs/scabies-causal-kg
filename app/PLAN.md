# 임상의용 열람기 계획

매일 작은 개선 하나. 새 세션은 이 파일과 `app/README.md`의 규칙부터 읽는다.

## 매일 작업 순서

1. `main`을 받아 muse의 새 커밋(`PROGRESS.md` 최신 Day, `paper/manuscript.md`)을 읽는다. 그래프·원고가 바뀌었으면 그 변화가 화면에 제대로 나오는지부터 확인한다.
2. 아래 "다음 할 일"에서 하나를 고른다(위에서부터). 사용자 결정이 필요한 항목은 건너뛰고 보고에 적는다.
3. `app/` 안에서만 고친다. 저장소에 없는 간선·주장·출처는 절대 넣지 않는다.
4. 검사: `python3 -m unittest discover -s app/tests -v`, `python3 -m unittest discover -s tests`, 가능하면 `app/tests/dom_check.js`.
5. 이 파일의 "작업 기록"에 한 줄 추가, "다음 할 일" 갱신.
6. 새 브랜치에 커밋하고 PR을 연다. 기본 브랜치에 푸시하거나 병합하지 않는다.

## 작업 기록

- 2026-12-27 — 첫 버전. 정적 웹앱(`index.html`/`app.js`/`style.css`) + 저장소에서 데이터를 만드는 `build_data.py` + `serve.py`. 기능: 노드 검색(라벨·타입·온톨로지 ID), 계층 그래프 그림(간선 종류별 선 모양, 근거 확인 안 된 간선 빨간색), 노드별 기전 경로와 메타패스 점수, 간선별 근거(라벨, PMID·DOI 유무, 원고 §4.6 문헌 점검 본문과 참고문헌 링크), 근거 표, 온톨로지 매핑 표, 안내 탭. 테스트 10개(`app/tests/test_build_data.py`) + jsdom 화면 검사.
- 2026-12-27 — 간선 출처 필드 대비: 검토 PR #5(열림)가 쓰는 `source_pmid`·`source_doi`·`evidence_status`를 읽어, 간선 상세·근거 표에 PMID·DOI 링크와 근거 상태(예: 시험관 연구로 지지, 연관만 확인, 근거 확인 안 됨)를 보여준다. `evidence_status`가 `unsupported…`이면 원고 점검과 같이 빨간 선·경로 경고로 표시. PR #5 브랜치에서 빌드해 확인: 노드 19·간선 18, PMID가 붙은 간선 2개(36451837, 25730203)가 화면에 링크로 나오고, 보체 억제인자 간선은 근거 확인 안 됨으로 표시됨. 테스트 12개.

- 2026-12-28 — PR #6 병합(PR #5와 함께). Ahn 요청으로 GitHub Pages 게시 워크플로(`.github/workflows/pages.yml`) 추가: main 푸시마다 빌드·앱 테스트 후 화면 파일만 게시. Ahn이 Settings > Pages Source를 GitHub Actions로 바꾸는 중.

- 2026-12-28 — PR #7 병합, GitHub Pages 게시 성공(배포 상태 success; 이 실행 환경에서는 github.io가 막혀 화면은 직접 확인 못 함). Ahn 요청 "환자 병변 사진을 올리면 위치·근거 표시": 자동 판독 모델이 없어 Ahn 선택으로 **의사가 직접 표시하는 방식**을 첫 화면으로 추가. 소견·부위 선택지는 매핑 표(VisualPhenotype/BurrowTrack/BodySite, 사진으로 볼 수 없는 pruritus·검사 표현형 제외)에서, 그래프 노드 연결은 같은 타입 + 라벨 단어 일치로(`build_data.photo_choices`). 사진은 object URL로만 표시, 네트워크·저장 코드 없음을 테스트로 고정.

## 현재 데이터에서 확인한 사실 (2026-12-27, main `cfa06fc`)

- 그래프는 합성 예시 + OptimusKG 앵커(노드 18, 간선 17). 인과 방향·타입 경고 0.
- main 기준으로는 어떤 간선에도 PMID·DOI 속성이 없다. "literature" 라벨 간선 3개도 마찬가지. PR #5가 병합되면 2개 간선에 `source_pmid`·`source_doi`가 생기고 앱이 그대로 보여준다(코드 주석에만 있는 PMID는 데이터가 아니라 표시하지 않는다).
- 원고 §4.6이 `MITE_COMPLEMENT_INHIBITOR -modulates-> TH17`을 근거 없음으로 보고한다. 이 간선이 든 경로가 메타패스 1위(점수 1.000)라 화면에서 경고로 표시한다.
- 온톨로지 verified ID가 실제로 붙는 노드는 4개뿐이다(`SITE_FINGER_WEB`, `local:scabies`, mite infestation, HP_6000899). 예: 구진 노드 라벨이 "Papule with excoriation"이라 매핑 표의 `papule`(HP:0200034)과 이름이 달라 붙지 않는다.

## 다음 할 일 (위에서부터 하나씩)

0. **사진 표시 화면 다듬기**: 표시 결과를 화면 인쇄용 요약으로 내보내기(사진 포함 여부는 사용자가 고름, 파일 저장은 사용자 브라우저에서만), 한 사진에 여러 표시를 비교. 자동 판독은 PanDerm 실제 추론과 IRB 승인 데이터로 학습한 판독 헤드가 저장소에 생기기 전에는 넣지 않는다.

1. **합성 CSV 그래프 보기 추가**: `examples/synthetic_csv`(`load_csv_dir`) 그래프를 두 번째 데이터셋으로 고를 수 있게 하고, 굴 자국 기하(길이·굴곡도)를 노드 상세에 표시.
2. **OptimusKG 커버리지 음성 결과 표시**: 원고 §4.1 본문을 `local:scabies` 노드 상세와 안내 탭에 그대로 옮겨 보여주기(왜 지역 노드인지).
3. **경로 비교 보기**: 같은 소견으로 가는 경로들을 나란히 놓고 간선별 근거 라벨·출처 유무를 표로 비교.
4. **모바일·인쇄 레이아웃**: 좁은 화면에서 그래프 대신 목록 우선, 노드 상세 인쇄용 요약.
5. **원고 다른 절 연결**: muse가 원고에 간선별 문헌 점검을 더 쓰면 `edge_reviews.json`에 그 절을 연결(원고에 있는 것만).
6. **PR #5 병합 후 확인**: main에서 빌드해 PMID·근거 상태가 그대로 나오는지 보고, 원고 §4.6이 갱신되면 `edge_reviews.json` 연결이 맞는지 확인. 새 속성 이름이 생기면 `build_data.py`의 `PMID_KEYS`/`DOI_KEYS`/`EVIDENCE_STATUS_KO`에 더한다(값을 지어내지 않는다).

## 사용자 결정이 필요한 것 (하기 전에 묻기)

- **웹 공개**: 2026-12-28 Ahn 요청으로 GitHub Pages 게시 설정을 추가했다(주소 https://jhahncs.github.io/scabies-causal-kg/). 게시 내용은 main과 같으니, 화면에 넣는 것은 공개된다는 점을 늘 염두에 둔다.
- **CI에 앱 테스트 추가**: `.github/workflows/tests.yml`은 muse 영역이라 고치기 전에 확인.
- **노드 라벨 한국어 병기**: 라벨 번역을 데이터에 더하는 일이라 승인 필요.
- **보체 억제인자 → Th17 간선 처리**: 연구 쪽 결정(제거/강등/재배선)이 나면 화면은 그 결과를 따라간다. 앱이 먼저 바꾸지 않는다.
