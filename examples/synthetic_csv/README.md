# 합성 CSV 예시 (병원 데이터 아님)

Day 7 CSV 입력 형식의 예시다. 전부 손으로 만든 합성 값이며 실제 환자·병원
데이터가 아니다. 이미지 파일 자체는 포함하지 않는다(`file_name`은 이름만).

형식 규칙은 `scabies_kg/csv_input.py`의 `TABLE_SCHEMAS`가 정본이다.
핵심: 비식별 ID만 사용, 시간은 `*_day_offset`(첫 기록일=0) 상대 일수만,
절대 날짜·환자 식별 컬럼은 로더가 거부한다.

```bash
python3 main.py --csv-dir examples/synthetic_csv
```
