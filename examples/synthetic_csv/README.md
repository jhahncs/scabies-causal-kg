# 합성 CSV 예시 (병원 데이터 아님)

Day 7 CSV 입력 형식의 예시다. 전부 손으로 만든 합성 값이며 실제 환자·병원
데이터가 아니다. `images/`의 jpg 3장도 절차적으로 그린 합성 일러스트이며
임상 이미지가 아니다(하단에 SYNTHETIC 표시). 굴 자국은 `burrow_tracks.csv`의
`polyline_xy`(128 좌표계)를 4배 확대해 512x512에 그렸다. 재생성:
`python3 examples/make_synthetic_images.py` (Pillow 필요). jpg는 바이너리라
GitHub 스냅샷 푸시에 포함되지 않으며, 생성 스크립트가 정본이다.

형식 규칙은 `scabies_kg/csv_input.py`의 `TABLE_SCHEMAS`가 정본이다.
핵심: 비식별 ID만 사용, 시간은 `*_day_offset`(첫 기록일=0) 상대 일수만,
절대 날짜·환자 식별 컬럼은 로더가 거부한다.

```bash
python3 main.py --csv-dir examples/synthetic_csv
```
