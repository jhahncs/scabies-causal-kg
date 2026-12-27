# GPU 서버 실행 → 결과 전달 구조

방글이는 학교 내부망 GPU 서버에 직접 접속하지 않는다. Ahn이 VPN으로 접속해
아래를 실행하고, 결과 요약(`result.md`)을 채팅에 붙여넣어 주면 방글이가
다음 단계를 정한다.

## 처음 한 번만: 준비

```bash
git clone https://github.com/jhahncs/scabies-causal-kg.git
git clone https://github.com/SiyuanYan1/PanDerm.git   # 상류, 저장소 밖
# 체크포인트: 상류 README의 Google Drive 링크에서
# panderm_ll_data6_checkpoint-499.pth 를 받아 저장소 밖(예: ~/)에 둔다
# 라이선스 CC-BY-NC-ND 4.0: 가중치 재배포·미세조정 파생 공개 금지
```

torch가 없으면 가상환경에 상류 고정 버전(torch 2.4.1 / torchvision 0.19.1)을
설치한다. 있는지 모르겠으면 일단 아래 실행부터 하면 환경 점검이 알려준다.

## 매번: 실행 한 줄

```bash
cd scabies-causal-kg && git pull
python3 gpu_handoff/run_on_gpu.py \
    --checkpoint ~/panderm_ll_data6_checkpoint-499.pth \
    --upstream-repo ~/PanDerm
```

체크포인트가 아직 없으면 인자 없이 실행해도 환경 점검 결과는 나온다.

## 결과 전달

실행이 끝나면 `gpu_result_<날짜시각>/result.md`가 생기고 화면에도 출력된다.
그 내용을 그대로 방글이에게 붙여넣어 주면 된다.

- 포함: OS·GPU·torch/CUDA 여부, 단위 테스트 결과, PanDerm 준비 상태와
  막힌 항목, 합성 이미지 인코딩 결과(차원·노름·pooling·벡터 앞 5개)
- 제외: 비밀번호, 내부 IP, 임베딩 전체 벡터, 체크포인트
  (임베딩은 `gpu_result_*/embeddings/`에 서버에만 남는다)

## 규칙

- 병원 임상 이미지는 비식별화·IRB 확인 전 서버에도 올리지 않는다.
  기본 실행은 합성 이미지 3장(`syn_i001~003.jpg`)만 인코딩한다.
- 막힌 단계가 있어도 스크립트는 죽지 않고 어디서 막혔는지 기록한다.
  그 기록을 붙여넣어 주면 방글이가 다음 명령을 만들어 준다.
