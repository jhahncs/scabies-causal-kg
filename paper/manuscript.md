# 옴(scabies) 이미지–인과 지식그래프: 관측과 추론을 분리한 점진적 구축

**상태: 초안 (Day 17까지의 작업 기준, 2026-12-27)**
저자: 미정
대응: 안진현 (제주대학교)

---

## 초록 (Abstract)

옴(scabies)은 전 세계적으로 질병 부담이 큰 기생충성 피부질환이지만, 임상 이미지에서 관찰되는 소견(굴 자국, 구진, 딱지)과 그 소견을 만들어내는 진드기–숙주 기전 사이의 연결은 흩어진 문헌으로만 존재한다. 이 연구는 임상 이미지 관측 층과 기전 추론 층을 **코드 구조 수준에서 분리한** 옴 인과 지식그래프(KG)를 만들고, 그 위에서 검증 우선순위를 매기는 메타패스 순위화 절차를 제안한다.

현재까지 구축된 것은 (1) 노드 17종·간선 15종과 온톨로지 순서 tier를 갖는 스키마, (2) 인과 방향 검사와 간선–노드 타입 소프트 검사를 수행하는 인메모리 그래프, (3) OptimusKG 키워드 부분그래프 추출기와 지역(local) 옴 질병 노드 앵커링, (4) 비식별 규칙을 코드로 강제하는 병원 메타데이터 CSV 입력 스키마, (5) 굴 자국 중심선 기하 계산, (6) HPO/UBERON/MONDO 매핑 표(검증 14/16), (7) PanDerm 파운데이션 모델 연결(사전점검 단계까지), (8) 메타패스 추출·순위화다. 합성 예시 그래프는 노드 13·간선 12, OptimusKG 앵커 병합 후 노드 18·간선 17이며, 인과 방향 경고와 타입 경고는 0건이다. 단위 테스트 97개가 통과한다.

중요한 음성 결과 두 가지를 보고한다. 첫째, OptimusKG(LCC v3.2)에는 "scabies"라는 이름의 질병 노드가 없고, 이름이 일치하는 시드는 표현형 `HP_6000899` 하나뿐이다. 둘째, 합성 예시 그래프에 넣어 둔 "진드기 보체 억제인자 → Th17 반응" 간선은 문헌 확인 결과 **근거가 없다**: 보체를 억제하는 진드기 분자(SMIPP-S, SMSB4)는 보체·호중구 기능을 겨냥하고, Th17/IL-17 변화는 별도의 분자(아르기닌 키나아제)와 딱지옴 중증도 연구에서 보고된다. 이 간선은 예시 데이터로 표시하고 제거 또는 재배선 여부를 미결 과제로 남긴다.

아직 임상 이미지 추론과 병원 데이터 적용은 수행하지 않았다. 이 원고는 완성된 결과의 보고가 아니라, 재현 가능한 중간 상태의 기록이다.

**주제어:** 옴, 지식그래프, 인과 추론, 메타패스, 피부과 파운데이션 모델, 온톨로지 매핑

---

## 1. 서론

### 1.1 배경

옴은 진드기 *Sarcoptes scabiei*가 일으키는 전염성 피부질환이다. GBD 2015 분석에서 옴은 전 세계 DALY의 0.21%를 차지했고, 부담은 동아시아·동남아시아·오세아니아·열대 라틴아메리카·남아시아에 집중되며 소아·청소년·고령층에서 특히 크다 [1]. GBD 2013 피부질환 분석에서도 옴은 피부질환 DALY의 한 축으로 집계된다 [2].

진단은 여전히 임상 관찰에 크게 의존한다. 2020년 IACS(International Alliance for the Control of Scabies) 합의 기준은 진단 확실성을 3단계(확진/임상적/의심)와 8개 하위범주로 정리했고, 확진은 진드기 또는 그 산물의 직접 관찰을 요구한다 [3]. 라이베리아 지역사회 검증 연구에서 구진은 97.8%에서, 굴 자국은 46.7%에서 관찰됐고 더모스코피 양성은 13.3%에 그쳤다 [4]. 즉 **굴 자국은 특이도가 높지만 민감도가 낮은 소견**이며, 이미지 기반 보조 진단이 의미를 갖는 지점이 여기에 있다.

### 1.2 문제 설정

임상 이미지에서 무엇을 보았는가(관측)와, 그 소견이 왜 생겼는가(기전)는 다른 종류의 지식이다. 기존 생의학 지식그래프는 주로 후자를 다루고, 이미지 기반 모델은 주로 전자를 다룬다. 두 층을 한 그래프에 넣으면 편리하지만, 경로 탐색에서 "이미지에서 관찰됨"과 "기전적으로 유발함"이 섞이면 근거 없는 인과 주장이 만들어진다.

이 연구의 설계 전제는 하나다. **관측·연관·증거·기전 간선을 타입 수준에서 분리하고, 경로 탐색이 그 구분을 지키도록 강제한다.**

### 1.3 기여

1. 옴에 특화된 노드/간선 타입 체계와 온톨로지 순서 tier를 정의하고, 인과 방향과 간선–노드 타입을 소프트 검사로 검증한다.
2. OptimusKG의 옴 커버리지를 실제 데이터로 측정하고(음성 결과 포함), 지역 옴 질병 노드를 앵커로 병합하는 멱등 절차를 만든다.
3. 비식별 규칙(상대 일수만 허용, 식별자 컬럼 거부)을 코드로 강제하는 병원 메타데이터 CSV 스키마를 제안한다.
4. 기전 간선만 따르는 메타패스 순위화로 "먼저 검증할 가설"의 순서를 투명하게 산출한다.
5. 자체 문헌 점검으로 예시 그래프의 근거 없는 간선 1건을 찾아 보고한다.

---

## 2. 관련 연구

**생의학 지식그래프.** PrimeKG는 질병 중심의 다중모달 지식그래프로 정밀의학 응용의 기반을 제공했다 [5]. 그 후속인 OptimusKG는 분자·해부·임상·환경 영역을 아우르는 다중모달 라벨 속성 그래프로, 최상위 스키마를 강제하면서 타입별 속성·상호참조·출처를 유지한다 [6]. OptimusKG 저자들은 PaperQA3 에이전트로 간선의 문헌 근거를 표본 점검했고, 표본 간선의 70.0%만 문헌 지지를 받았다고 보고한다 [6]. 이 수치는 본 연구가 OptimusKG 간선을 인과가 아니라 **연관 기록**으로만 취급하는 설계 근거가 된다.

**온톨로지.** 질병은 Mondo [7], 표현형은 HPO [8], 해부 부위는 UBERON [9]으로 고정한다. 용어 조회는 EBI OLS4 [10]를 사용한다.

**메타패스.** 이종 정보망에서 노드·간선 타입의 패턴으로 경로를 묶는 메타패스 개념은 PathSim [11]에서 제시됐다. 본 연구는 유사도 계산이 아니라 **기전 경로의 설명 가능한 순위화**에 메타패스를 사용한다.

**피부과 파운데이션 모델.** PanDerm은 11개 기관, 4개 모달리티의 200만 장 이상 피부 이미지로 자기지도 사전학습된 다중모달 피부과 비전 파운데이션 모델이다 [12]. 본 연구는 PanDerm을 이미지 인코더로 쓰되, 가중치 라이선스(CC-BY-NC-ND 4.0) 때문에 가중치와 상류 코드를 저장소에 넣지 않는다.

**옴 기전 문헌.** 진드기의 불활성 세린 단백질분해효소 유사체(SMIPP-S)는 촉매 삼인조가 변이되어 효소 활성이 없고 [13], 보체 렉틴 경로를 강하게 억제한다 [14]. 진드기 세린 단백질분해효소 억제제 SMSB4는 보체 매개 호중구 기능을 방해해 *S. aureus* [15] 및 A군 연쇄상구균 [16]의 생존을 돕는다. 불활성 시스테인 단백질분해효소 유사체(SMIPP-C)는 응고를 촉진하고 섬유소용해를 지연시켜 표재성 미세혈전 형성에 관여한다 [17]. Th17/IL-17 축은 다른 계통의 근거를 갖는다: 돼지 모델에서 딱지옴 중증도는 Th2(IL-4, IL-13)와 Th17(IL-17, IL-23) 상향조절과 연관됐고 [18], 환자 피부·혈청에서 IL-17A 상승이 보고됐으며 [19], *S. scabiei* 아르기닌 키나아제 재조합 단백질은 IL-17 분비를 촉진했다 [20].

---

## 3. 방법

### 3.1 스키마와 방향 검사

노드 타입 17종(Episode, ClinicalImage, BurrowTrack, Lesion, BodySite, VisualPhenotype, MiteFactor, Exposure, SkinBarrier, HostGene, Pathway, ImmuneResponse, Disease, ClinicalForm, DiseaseCourseStage, Treatment, Outcome)과 간선 타입 15종을 정의한다. 간선은 네 부류로 나뉜다.

| 부류 | 간선 | 의미 |
|---|---|---|
| 관측(7) | has_image, contains, extracted_from, located_in, consistent_with, treated_by, associated_with | 어디서 무엇을 보았는지에 대한 기록 |
| 증거(1) | indicates | 관측에서 추정 원인으로 거슬러 가리킴 |
| 기전(7) | disrupts, modulates, participates_in, mediates, causes, precedes, reduces | 전방 인과 주장 |

각 노드 타입에 온톨로지 순서 tier(Treatment 0 → MiteFactor/Exposure 1 → SkinBarrier/HostGene 2 → Pathway/ImmuneResponse 3 → VisualPhenotype/BurrowTrack/Lesion 4 → Disease/ClinicalForm/DiseaseCourseStage 5 → Outcome 6; 구조 노드는 tier 없음)를 부여하고, 기전 간선이 tier를 역행하면 경고한다. 별도로 간선 타입별 허용 출발·도착 노드 타입(`EDGE_TYPE_CONSTRAINTS`)을 명시해 두 번째 소프트 검사를 수행한다. 두 검사 모두 **경고만 내고 간선을 거부하지 않는다**. 실제 데이터를 먼저 들여다보고 규칙을 굳히기 위해서다.

Day 17에서 OptimusKG의 `DIS`를 `Disease`, `EXP`를 `Exposure`로 분리했다. 질병 자체와 임상형(일반/딱지옴), 일반 노출과 진드기 유래 요인(`MiteFactor`)을 같은 타입으로 접으면, 연관 이웃이 기전 노드로 둔갑해 경로 탐색과 타입 검사를 통과하기 때문이다.

### 3.2 기전 지식 원천: OptimusKG

OptimusKG는 Harvard Dataverse에 Apache Parquet로 배포되며 `optimuskg` 파이썬 클라이언트로 받는다 [6]. 로더는 키워드 시드 노드의 1-hop 부분그래프만 추출하는 lazy Polars 스캔으로 구현했다(전체 테이블을 메모리에 올리면 실행 환경이 죽는다). 다운로드 구간에서 Dataverse가 기본 User-Agent에 HTTP 403을 반환하는 문제를 확인해, 해당 구간에만 설명형 User-Agent를 적용한다.

OptimusKG 간선은 큐레이션된 연관이므로 전부 `associated_with` + `evidence_type="optimuskg_association"`으로 변환한다. Day 16에서 `undirected` 열을 반영해, 무방향 간선은 순서 없는 쌍으로 합치고 방향 간선(PARENT 계층 포함)은 방향을 유지한다.

### 3.3 지역 옴 노드와 앵커 병합

OptimusKG에 옴 질병 노드가 없으므로(§4.1), 지역 노드 `local:scabies`(Disease)를 만들고 Day 4에서 확인한 4개 앵커에 연결한다: `MONDO_0004389 mite infestation`(is_a_candidate), `HP_6000899 Positive skin scabies test`(has_phenotype_test), `CHEMBL1525 PERMETHRIN`·`CHEMBL3183440 Crotamiton`(treated_by). 앵커 노드 ID는 로더 내부 형식(`optimuskg:<label>:<id>`)을 그대로 써서 실제 부분그래프와 병합해도 중복이 생기지 않고, 병합은 멱등하다. 약물 정의에 scabies가 언급된다는 사실은 **커버리지 증거이지 효능 주장이 아니다.**

### 3.4 병원 메타데이터 CSV 입력과 비식별

병원 데이터 명세 확정 전에, 우리가 요청할 표 형식을 먼저 정의했다: `episodes`, `images`, `burrow_tracks`, `lesions`, `treatments` 5개 표를 ID 외래키로 연결한다. 비식별 원칙을 코드로 강제한다.

- 시간은 `*_day_offset`(첫 기록일 = 0) 상대 일수만 허용한다.
- `patient_name`, `birth_date`, `captured_date` 등 식별자·절대 날짜 컬럼이 하나라도 있으면 **로드 전체를 거부**한다.
- `file_name`은 basename만 허용하고 이미지 파일은 저장소 밖에 둔다.
- 모르는 컬럼, 중복 ID, 끊긴 외래키, enum·범위 위반을 한 번에 모아 보고한다.

로딩은 관측 층만 만든다. 인과·`indicates` 간선은 CSV에서 추론하지 않는다.

### 3.5 굴 자국 기하

중심선 폴리라인에서 호 길이(px), 현 길이, 굴곡도(tortuosity = 호/현), 경계상자, 평균·최대 전환 각도를 계산한다. 닫힌 고리(현 = 0)는 굴곡도를 `inf`가 아니라 `None`으로 보고한다. mm 환산은 촬영 기준자에서 온 배율이 주어질 때만 수행하고, 배율이 없으면 mm 값을 만들지 않는다. 계산값은 기록된 길이와 **따로** 저장하고 비율로 대조한다(폴리라인 좌표계가 축소 이미지 기준일 수 있어 불일치를 오류로 막지 않는다).

### 3.6 온톨로지 매핑

로컬 용어 16개를 HPO/UBERON/MONDO에 매핑하는 표(`mappings/ontology_mappings.csv`)를 두고, 출처를 확인한 행만 `verified`로 둔다. OLS4 [10] 검색 API로 candidate를 조회해 exact label / exact synonym / no exact match로 분류하고, **exact label만 자동 승격 대상**이며 동의어 일치와 이웃 용어는 사람이 판단한다. `verified` 행만 그래프에 적용되고 기존 ID를 덮어쓰지 않는다. ID를 지어내지 않는 것이 규칙이다.

### 3.7 이미지 인코더 연결 (PanDerm)

PanDerm Large(ViT-L/16, 1024차원) [12]를 이미지 인코더로 쓴다. torch는 지연 임포트하고, 사전점검(`inference_preflight`)이 torch·Pillow·CUDA·체크포인트·상류 클론 중 빠진 것을 이름으로 보고한다. 풀링(`pool_features`)은 `[1024]`, `[1,1024]`, `[1,tokens,1024]`(CLS 토큰) 세 형태를 모두 처리하고 사용한 pooling 방식을 기록에 남긴다. **원본 임베딩 벡터는 KG 밖 JSON 파일로 저장하고, KG에는 모델·체크포인트·차원·norm·저장 경로 메타데이터만 둔다.** 가중치는 CC-BY-NC-ND 4.0이므로 저장소에 넣지 않고 재배포하지 않는다.

### 3.8 메타패스 추출과 순위화

후보 인과쌍 (X, Y)에 대해 **기전 간선만** 따르는 경로를 모으고, 노드 타입–간선 타입 패턴(메타패스)으로 묶어 순위를 매긴다 [11].

> score = mean(간선 근거 강도) × 방향 일관성

근거 강도는 간선의 `evidence_type`에서 온다(literature 1.0, transcriptome_candidate 0.6, candidate 0.4). 근거 종류가 없는 간선은 중립 0.5를 받고 **출력에 따로 표시**되어, 출처 없음이 조용히 보상받지 않는다. 방향 일관성은 tier를 역행하지 않는 단계의 비율이다. 동점이면 짧은 경로가 이긴다.

관측·연관(`associated_with`)·증거(`indicates`) 간선은 메타패스에 들어갈 수 없고, 넣으려 하면 거부된다. `exclude_direct` 옵션으로 직접 간선을 빼고 매개 경로만 볼 수 있다. **점수는 검증 우선순위 초안이지 인과 판정이 아니다.**

### 3.9 재현성

외부 패키지 없이 Python 3.10+에서 핵심 경로가 전부 실행된다(선택 의존성: torch, optimuskg). 실행 진입점은 `main.py`의 플래그들(`--anchored`, `--csv-dir`, `--ontology-map`, `--metapath`, `--validate-types`, `--optimuskg`, `--panderm-status`, `--panderm-preflight`, `--ols-lookup`, `--ols-review`)이다. 매일의 작업과 결과는 `PROGRESS.md`와 `reports/`에 날짜별로 기록한다.

---

## 4. 현재 상태와 결과

보고하는 수치는 2026-12-27 저장소 상태에서 실제로 실행해 얻은 값이다.

### 4.1 OptimusKG의 옴 커버리지 (음성 결과)

실제 OptimusKG LCC(v3.2 캐시, 저장소 밖)는 노드 191,737개, 간선 21,833,630개로 측정됐다. 이 안에서:

- **이름이 "scabies"인 질병(DIS) 노드는 없다.** 이름이 일치하는 시드는 표현형 `HP_6000899 Positive skin scabies test` 하나뿐이고, 1-hop 이웃은 부모 표현형 `HP_0430117` 하나다(노드 2, 간선 1).
- 속성에 scabies가 언급되는 노드: `CHEMBL1525 PERMETHRIN`, `CHEMBL3183440`(동의어 Crotamiton), `MONDO_0021201 skin infection`.
- 앵커 후보 `MONDO_0004389 mite infestation`은 존재하며 1-hop에 노드 7·간선 6(유전자 PTPRF, EGFLAM, IL31, IGHE 4개와 계층 간선 2개)을 갖는다.
- 간선 방향성: 전체 간선 중 `undirected=true` 19,495,372개(89.3%), `false` 2,338,258개(10.7%).
- 타입 분리 규모: DIS 36,740개, EXP 875개.

즉 옴은 이 그래프에서 질병 노드로 직접 접근할 수 없고, 지역 노드 + 명시적 앵커링이 필요하다. 이것이 §3.3의 설계 이유다.

### 4.2 그래프 크기와 검사 결과

| 그래프 | 노드 | 간선 | 인과 방향 경고 | 타입 경고 |
|---|---|---|---|---|
| 합성 예시 | 13 | 12 | 0 | 0 |
| 앵커 병합 | 18 | 17 | 0 | 0 |
| 합성 CSV | 19 | 18 | 0 | 0 |

일부러 뒤집은 `disrupts`(SkinBarrier → MiteFactor) 예시는 타입 검사에서 경고 2건을 낸다.

### 4.3 온톨로지 매핑

16개 용어 중 14개 verified(커버리지 0.875), 2개 candidate. 매핑 과정에서 확인한 명명 규칙: HPO는 피부 병변에 "Skin …" 접두사를, MONDO는 딱지옴을 "Norwegian scabies"로 부른다.

- 주요 verified: scabies → MONDO:0004525, crusted scabies → MONDO:0001951(Norwegian scabies, narrow), burrow track → HP:6000960(Serpiginous burrow; 정의에 "characteristic of scabies" 명시, narrow), papule → HP:0200034, interdigital space → UBERON:0036252, back → UBERON:0001137(dorsum, 동의어 일치를 사람이 승인).
- 미해결 candidate 2건: `ordinary scabies`(MONDO에 하위 분류 없음), `excoriation`(HPO에 해당 병변 용어 없음; HP:0012166 Skin-picking은 행동이므로 사용 불가).

MONDO에는 scabies 용어가 있으나 OptimusKG에는 해당 질병 노드가 없다는 점(§4.1)은, 온톨로지 커버리지와 지식그래프 커버리지가 별개임을 보여준다.

### 4.4 굴 자국 기하

합성 예시에서 SYN_B001은 호 길이 82.5px·굴곡도 1.083, SYN_B002는 95.4px·굴곡도 1.004로 계산됐고, 둘 다 기록값과 10% 이내로 일치했다. SYN_B003은 폴리라인이 없어 기하를 만들지 않는다. 구축 과정에서 합성 데이터 자체의 불일치(SYN_B001 기록값 140 vs 계산값 82.5)를 발견해 수정했다. 이는 기하 계산이 **기록 오류 탐지기로도 작동**함을 보여주는 사례다.

### 4.5 메타패스 순위화

합성 그래프에서 세 후보 쌍의 기전 경로는 다음과 같이 순위화됐다.

| 순위 | 경로 | 메타패스 | score | 근거 없는 간선 |
|---|---|---|---|---|
| 1 | 진드기 보체 억제인자 → Th17 반응 → 구진 | MiteFactor -modulates-> ImmuneResponse -causes-> VisualPhenotype | 1.000 | 0 |
| 2 | 진드기 단백질분해효소 → 피부 장벽 → 구진 | MiteFactor -disrupts-> SkinBarrier -causes-> VisualPhenotype | 0.700 | 0 |
| 3 | IL17A → IL-17 신호경로 → 구진 | HostGene -participates_in-> Pathway -mediates-> VisualPhenotype | 0.550 | 1 |

굴 자국 B001에서 구진까지의 기전 경로는 0개다. `indicates`와 `consistent_with`는 증거·관측 간선이라 메타패스 단계가 될 수 없기 때문이며, 이는 설계대로 동작한 것이다.

**중요: 1위 경로는 근거가 없다.** §4.6을 보라. 순위가 높은 이유는 그 간선에 `evidence_type="literature"`가 수작업으로 붙어 있기 때문이고, 점수 함수는 그 라벨이 맞는지 검증하지 않는다.

### 4.6 문헌 점검 결과: 근거 없는 간선 1건

합성 예시 그래프의 간선 `MITE_COMPLEMENT_INHIBITOR -modulates-> TH17 (evidence_type="literature", time_phase="early")`을 문헌과 대조했다.

- 보체를 억제하는 진드기 분자들의 보고된 표적은 **보체 경로와 호중구 기능**이다. SMIPP-S는 렉틴 경로를 억제하고 [14], SMSB4는 보체 매개 호중구 살균을 방해해 *S. aureus* [15]와 A군 연쇄상구균 [16]의 생존을 돕는다.
- Th17/IL-17 상승은 **다른 경로**로 보고된다: 돼지 딱지옴 모델에서 중증도와 IL-17·IL-23 상향조절의 연관 [18], 환자 피부·혈청 IL-17A 상승 [19], 그리고 *S. scabiei* 아르기닌 키나아제가 IL-17 분비를 촉진한 실험 [20].

검색한 범위에서 "진드기 보체 억제인자가 Th17 반응을 조절한다"는 직접 근거는 찾지 못했다. 따라서 이 간선은 `evidence_type="literature"` 라벨을 유지할 수 없다. 이 간선은 합성 예시 데이터의 일부이며 어떤 실제 환자 데이터에도 적용되지 않았지만, 메타패스 순위 1위를 차지하고 있다는 점에서 **라벨을 검증하지 않는 점수 함수의 약점**을 그대로 드러낸다. 처리 방안(제거, `candidate`로 강등, 또는 아르기닌 키나아제 → IL-17로 재배선)은 미결이다.

### 4.7 테스트와 CI

저장소 루트에서 `python3 -m unittest discover -s tests` 실행 시 **97개 테스트가 통과**한다. `tests/test_workflow.py`의 4개 테스트는 실행되지 않는다: 검사 대상인 `.github/workflows/tests.yml`이 저장소에 없기 때문이다. 이 워크플로 파일은 Day 15에 작성됐지만 푸시 권한(GitHub App workflow 권한) 문제로 로컬에만 남아 있다. 따라서 **CI는 아직 한 번도 실행된 적이 없고, Python 3.10–3.13 호환성은 검증되지 않았다**(로컬 검증은 3.12/3.13에서만 이뤄졌다).

### 4.8 아직 하지 않은 것

- PanDerm 실제 추론: 이 실행 환경에 torch·GPU·체크포인트가 없다. GPU 서버(A100 80GB 2장)에서 실행할 핸드오프 스크립트(`gpu_handoff/run_on_gpu.py`)까지만 준비했고, 임베딩 차원·pooling 형태는 첫 실제 실행에서 확인해야 한다.
- 병원 임상 이미지·메타데이터: 비식별화와 IRB/데이터 협약 확인 전까지 사용하지 않는다. 현재 모든 데이터는 합성이다.
- 실제 환자 데이터 기반의 어떤 인과 추정도 수행하지 않았다.

---

## 5. 논의

### 5.1 층 분리가 실제로 무엇을 막았는가

설계 원칙이 추상적 선언에 그치지 않았다는 증거가 두 가지 있다.

첫째, 굴 자국 B001에서 구진까지 **기전 경로가 0개**로 나온다(§4.5). 혼합 경로 탐색으로는 "굴 자국 → 진드기 단백질분해효소 → 피부 장벽 → 구진 → 일반 옴"이라는 그럴듯한 사슬이 나오지만, 첫 단계가 `indicates`(증거)라서 기전 경로에서는 배제된다. 관측에서 질병으로 가는 길이 "설명"처럼 보이는 것을 막는다.

둘째, OptimusKG 앵커 간선을 따라 `local:scabies`에서 퍼메트린까지 가는 경로는 연관 경로로만 존재하고 기전 경로로는 0개다. 약물 설명문에 scabies가 등장한다는 사실이 효능 주장으로 승격되지 않는다.

### 5.2 OptimusKG 간선의 문헌 지지율과 본 설계

OptimusKG 저자들의 자체 점검에서 표본 간선의 70.0%만 문헌 지지를 받았다 [6]. 외부 지식그래프의 간선을 그대로 인과 사슬에 넣으면 약 30%가 검증되지 않은 연결이 된다는 뜻이다. 본 연구가 OptimusKG 간선 전부를 `associated_with`로 강등한 것은 이 수치에 비추어 보수적이지만 타당한 선택이다.

### 5.3 자신의 근거 라벨도 믿지 말 것

§4.6의 사례는 더 불편한 교훈을 준다. 외부 지식그래프를 의심하는 것만으로는 부족하고, **우리가 직접 붙인 `evidence_type` 라벨도 검증 대상**이다. 현재 점수 함수는 라벨을 액면가로 받아들이므로, 잘못 붙은 "literature" 하나가 순위 1위를 만든다. 근거 라벨에 출처 식별자(PMID/DOI)를 필수로 붙이고 자동 대조하는 절차가 필요하다.

### 5.4 온톨로지 커버리지의 한계

16개 용어 중 2개는 적절한 온톨로지 용어가 없었다. `ordinary scabies`는 MONDO에 하위 분류가 없고, `excoriation`은 HPO에 병변 용어가 없다(가장 가까운 HP:0012166 Skin-picking은 행동 표현형이라 쓸 수 없다). 임상에서 일상적으로 쓰는 구분이 표준 온톨로지에 없는 경우가 있으며, 이런 경우 ID를 지어내기보다 로컬 라벨을 유지하고 공백을 기록하는 쪽이 낫다. 장기적으로는 온톨로지 쪽에 용어 추가를 제안하는 것이 올바른 해결이다.

---

## 6. 한계

1. **인과 주장이 아직 하나도 검증되지 않았다.** 그래프의 기전 간선은 문헌 또는 후보 수준의 수작업 입력이며, 메타패스 점수는 검증 우선순위 초안이다. 인과 식별(교란 통제, 개입, 반사실)은 전혀 수행하지 않았다.
2. **근거 없는 간선이 남아 있다.** §4.6의 "보체 억제인자 → Th17" 간선은 문헌 지지가 없는데도 순위 1위다. 처리 방안이 결정되지 않았다.
3. **데이터가 전부 합성이다.** 그래프 규모(노드 13–19)는 설계 검증용이며 통계적 의미가 없다. 병원 이미지·메타데이터는 아직 사용하지 않았다.
4. **이미지 모델이 실제로 돌지 않았다.** PanDerm 연결은 사전점검 단계까지이며, 1024차원·pooling 형태는 GPU 첫 실행에서 확인해야 한다. 이미지 → VisualPhenotype 노드 생성 경로는 코드로만 존재한다.
5. **CI가 실행된 적이 없다.** 워크플로 파일이 저장소에 없어 Python 3.10–3.13 호환성은 미검증이다(§4.7).
6. **OptimusKG 수치가 원 논문과 다르다.** 본 연구가 캐시에서 측정한 값은 노드 191,737·간선 21,833,630인데, 원 논문은 노드 190,939·간선 21,818,752를 보고한다 [6]. 데이터셋 버전 차이로 보이나 확인하지 않았다.
7. **온톨로지 매핑 2건이 미해결**이며, 1건(back → dorsum)은 exact label이 아니라 동의어 일치를 사람이 승인한 것이다.
8. **tier 기반 방향 검사는 거친 근사다.** 피드백 루프(가려움 → 긁기 → 장벽 손상 → 가려움)를 tier 순서로는 표현할 수 없다.
9. **시간 축의 위치가 정해지지 않았다.** 현재 Th17 노드는 `phase="late"`인데 들어오는 간선은 `time_phase="early"`다. 시간 정보를 노드와 간선 중 어디에 둘지 미결이다.

---

## 7. 향후 연구

1. **근거 라벨 검증 자동화.** 모든 기전 간선에 PMID/DOI를 필수화하고, 초록 수준에서 주장–간선 대조를 자동 수행한다. §4.6의 문제를 체계적으로 막는 것이 우선순위 1번이다.
2. **PanDerm 실제 추론.** GPU 서버에서 합성/공개 이미지 1장으로 차원·pooling을 확인한 뒤, 선형 프로빙으로 VisualPhenotype 헤드(굴 자국 유무, 병변 유형)를 학습한다.
3. **병원 데이터 적용.** IRB·데이터 협약 확인 후 실제 메타데이터를 §3.4 스키마와 대조하고, 폴리라인 좌표계·배율 기준자 유무를 명세에서 확정한다.
4. **시간 축 설계 확정** 및 피드백 루프를 표현할 수 있는 방향 검사(tier → DAG 또는 시간 인덱스 기반)로의 확장.
5. **인과 식별로의 이행.** 충분한 에피소드가 모이면 메타패스 상위 가설에 대해 교란 통제 하의 추정을 시도한다.
6. **온톨로지 공백 제안.** `ordinary scabies`, `excoriation`에 대한 용어 추가를 MONDO/HPO에 제안한다.

---

## 참고문헌

[1] Karimkhani C, Colombara DV, Drucker AM, Norton SA, Hay R, Engelman D, Steer A, Whitfeld M, Naghavi M, Dellavalle RP. The global burden of scabies: a cross-sectional analysis from the Global Burden of Disease Study 2015. *Lancet Infect Dis.* 2017;17(12):1247–1254. doi:10.1016/S1473-3099(17)30483-8 (PMID 28941561)

[2] Karimkhani C, Dellavalle RP, Coffeng LE, et al. Global Skin Disease Morbidity and Mortality: An Update From the Global Burden of Disease Study 2013. *JAMA Dermatol.* 2017;153(5):406–412. doi:10.1001/jamadermatol.2016.5538 (PMID 28249066)

[3] Engelman D, Yoshizumi J, Hay RJ, et al. The 2020 International Alliance for the Control of Scabies Consensus Criteria for the Diagnosis of Scabies. *Br J Dermatol.* 2020;183(5):808–820. doi:10.1111/bjd.18943 (PMID 32034956)

[4] Walker SL, Collinson S, Timothy J, et al. A community-based validation of the International Alliance for the Control of Scabies Consensus Criteria by expert and non-expert examiners in Liberia. *PLoS Negl Trop Dis.* 2020;14(10):e0008717. doi:10.1371/journal.pntd.0008717 (PMID 33017426)

[5] Chandak P, Huang K, Zitnik M. Building a knowledge graph to enable precision medicine. *Sci Data.* 2023;10:67. doi:10.1038/s41597-023-01960-3

[6] Vittor L, Noori A, Arango I, Polonuer J, Rodriques S, White A, Clifton DA, Zitnik M. Unifying biomedical knowledge in a modern multimodal graph. arXiv:2604.27269 (2026). [OptimusKG]

[7] Vasilevsky NA, Toro S, Matentzoglu N, et al. Mondo: integrating disease terminology across communities. *Genetics.* 2025. doi:10.1093/genetics/iyaf215

[8] Gargano MA, Matentzoglu N, Coleman B, et al. The Human Phenotype Ontology in 2024: phenotypes around the world. *Nucleic Acids Res.* 2024;52(D1):D1333–D1346. doi:10.1093/nar/gkad1005

[9] Mungall CJ, Torniai C, Gkoutos GV, Lewis SE, Haendel MA. Uberon, an integrative multi-species anatomy ontology. *Genome Biol.* 2012;13(1):R5. doi:10.1186/gb-2012-13-1-r5

[10] McLaughlin JA, Lagrimas J, Iqbal H, Parkinson H, Harmse H. OLS4: a new Ontology Lookup Service for a growing interdisciplinary knowledge ecosystem. *Bioinformatics.* 2025;41(5):btaf279. doi:10.1093/bioinformatics/btaf279

[11] Sun Y, Han J, Yan X, Yu PS, Wu T. PathSim: meta path-based top-K similarity search in heterogeneous information networks. *Proc VLDB Endow.* 2011;4(11):992–1003. doi:10.14778/3402707.3402736

[12] Yan S, Yu Z, Primiero C, et al. A multimodal vision foundation model for clinical dermatology. *Nat Med.* 2025. doi:10.1038/s41591-025-03747-y [PanDerm]

[13] Fischer K, Langendorf CG, Irving JA, et al. Structural mechanisms of inactivation in scabies mite serine protease paralogues. *J Mol Biol.* 2009;390(4):635–645. doi:10.1016/j.jmb.2009.04.082 (PMID 19427318)

[14] Reynolds SL, Pike RN, Mika A, et al. Scabies mite inactive serine proteases are potent inhibitors of the human complement lectin pathway. *PLoS Negl Trop Dis.* 2014;8(5):e2872. doi:10.1371/journal.pntd.0002872 (PMID 24854034)

[15] Swe PM, Fischer K. A scabies mite serpin interferes with complement-mediated neutrophil functions and promotes staphylococcal growth. *PLoS Negl Trop Dis.* 2014;8(6):e2928. doi:10.1371/journal.pntd.0002928 (PMID 24945501)

[16] Swe PM, Christian LD, Lu HC, Sriprakash KS, Fischer K. Complement inhibition by *Sarcoptes scabiei* protects *Streptococcus pyogenes*. *PLoS Negl Trop Dis.* 2017;11(3):e0005437. doi:10.1371/journal.pntd.0005437 (PMID 28278252)

[17] Fernando DD, Reynolds SL, Hartel G, Cribier B, Ortonne N, Jones MK, Fischer K. A unique group of scabies mite pseudoproteases promotes cutaneous blood coagulation and delays plasmin-induced fibrinolysis. *PLoS Negl Trop Dis.* 2021;15(1):e0008997. doi:10.1371/journal.pntd.0008997 (PMID 33406071)

[18] Mounsey KE, Murray HC, Bielefeldt-Ohmann H, et al. Prospective study in a porcine model of *Sarcoptes scabiei* indicates the association of Th2 and Th17 pathways with the clinical severity of scabies. *PLoS Negl Trop Dis.* 2015;9(3):e0003498. doi:10.1371/journal.pntd.0003498 (PMID 25730203)

[19] Matar AM, Shehata WA, Kora MA, Shendi SS. Tissue and circulating levels of IL-17A and FoxP3+ in patients with scabies: Correlation with clinical features. *Mol Biochem Parasitol.* 2024;260:111652. doi:10.1016/j.molbiopara.2024.111652 (PMID 39209219)

[20] Xu Y, Xu Z, Gu X, et al. Immunomodulatory effects of two recombinant arginine kinases in *Sarcoptes scabiei* on host peripheral blood mononuclear cells. *Front Immunol.* 2022;13:1035729. doi:10.3389/fimmu.2022.1035729 (PMID 36451837)

---

### 참고문헌 확인 방법

[1]–[4], [13]–[20]은 PubMed에서 PMID와 DOI로 확인했다(제목·저자·연도·초록 대조). [5], [7]–[9], [11], [12]는 OpenAlex에서 DOI로 확인했다. [10]은 OpenAlex에서 확인했다. [6]은 arXiv 초록 페이지에서 제목·저자·초록을 직접 확인했다(정식 저널 게재본은 확인하지 못했다). 확인하지 못한 문헌은 인용하지 않았다.

### 문서 규칙 (매일 갱신 시)

- 이 원고는 저장소의 실제 상태만 기술한다. 실행해서 확인하지 않은 수치는 쓰지 않는다.
- 새 참고문헌은 PMID 또는 DOI로 확인한 뒤에만 추가한다.
- 근거가 없다고 확인된 간선은 삭제하지 말고 §4.6과 §6에 남긴다.
