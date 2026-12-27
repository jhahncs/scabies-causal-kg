#!/usr/bin/env python3
"""GPU 서버에서 Ahn이 직접 실행하고 결과를 방글이에게 전달하기 위한 스크립트.

한 번 실행하면 gpu_result_<날짜시각>/ 폴더에:
  result.md   - 채팅에 그대로 붙여넣을 요약 (비밀번호·내부 IP·임베딩 벡터 없음)
  result.json - 기계 판독용 전체 기록
  embeddings/ - 임베딩 벡터 (서버에만 둔다, 전달하지 않아도 됨)
가 생긴다. 막힌 단계가 있어도 죽지 않고, 어디서 막혔는지 기록하고 끝난다.

사용법 (저장소 루트에서):
  python3 gpu_handoff/run_on_gpu.py \
      --checkpoint ~/panderm_ll_data6_checkpoint-499.pth \
      --upstream-repo ~/PanDerm
체크포인트/상류가 아직 없으면 인자 없이 실행해도 환경 점검 결과는 나온다.
"""
from __future__ import annotations
import argparse, json, platform, shutil, subprocess, sys, traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()[:2000]
    except Exception as e:
        return f"(실행 실패: {e})"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", default=None)
    ap.add_argument("--upstream-repo", default=None)
    ap.add_argument("--variant", default="large")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--images", nargs="*", default=None,
                    help="인코딩할 이미지 경로들. 생략하면 합성 이미지 3장을 생성해 사용")
    args = ap.parse_args()

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / f"gpu_result_{stamp}"
    (out / "embeddings").mkdir(parents=True, exist_ok=True)
    result = {"stamp": stamp, "steps": {}}

    # 1) 환경 점검 (민감정보 제외)
    env = {
        "os": platform.platform(), "python": sys.version.split()[0],
        "gpu": run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader"]) if shutil.which("nvidia-smi") else "nvidia-smi 없음",
        "disk_home": run(["df", "-h", str(Path.home())]).splitlines()[-1:],
        "outbound_github": run(["curl", "-sI", "-m", "5", "https://github.com"]).splitlines()[:1],
    }
    try:
        import torch
        env["torch"] = torch.__version__
        env["cuda_available"] = torch.cuda.is_available()
        env["cuda_device_count"] = torch.cuda.device_count()
        if torch.cuda.is_available():
            env["cuda_device_name"] = torch.cuda.get_device_name(0)
    except Exception as e:
        env["torch"] = f"없음/오류: {e}"
    result["steps"]["environment"] = env

    # 2) 코드 자체 테스트
    result["steps"]["unit_tests"] = run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"], timeout=300).splitlines()[-3:]

    # 3) PanDerm 준비 상태
    from scabies_kg.panderm import PanDermConfig, PanDermEncoder, inference_preflight
    config = PanDermConfig(checkpoint_path=args.checkpoint, variant=args.variant,
                           upstream_repo_path=args.upstream_repo, device=args.device)
    pre = inference_preflight(config)
    result["steps"]["panderm_preflight"] = {
        "ready": pre["ready_for_inference"], "blockers": pre["blockers"],
        "checks": pre["checks"], "checkpoint_size_bytes": pre["checkpoint_size_bytes"]}

    # 4) 준비됐으면 합성 이미지 인코딩 (병원 이미지 금지)
    encoded = []
    if pre["ready_for_inference"]:
        images = [Path(p) for p in args.images] if args.images else []
        if not images:
            gen = ROOT / "examples" / "make_synthetic_images.py"
            result["steps"]["synthetic_images"] = run([sys.executable, str(gen)])
            images = sorted((ROOT / "examples/synthetic_csv/images").glob("syn_i*.jpg"))
        encoder = PanDermEncoder(config)
        for img in images:
            try:
                rec, vec = encoder.encode_with_vector(
                    img, embedding_out=out / "embeddings" / f"{img.stem}.json")
                encoded.append({"image": img.name, "dimension": rec.dimension,
                                "l2_norm": round(rec.l2_norm, 4), "pooling": rec.pooling,
                                "vector_head": [round(v, 4) for v in vec[:5]]})
            except Exception:
                encoded.append({"image": img.name, "error": traceback.format_exc()[-1500:]})
    result["steps"]["encoded"] = encoded

    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    lines = [f"# GPU 실행 결과 {stamp}", "",
             f"- OS/Python: {env['os']} / {env['python']}",
             f"- GPU: {env['gpu']}",
             f"- torch: {env['torch']}, CUDA: {env.get('cuda_available')}",
             f"- 단위 테스트: {result['steps']['unit_tests']}",
             f"- PanDerm 준비: {pre['ready_for_inference']}"]
    if pre["blockers"]:
        lines += ["- 막힌 항목:"] + [f"  - {b}" for b in pre["blockers"]]
    for e in encoded:
        lines.append(f"- 인코딩 {e['image']}: " +
                     (f"dim={e['dimension']}, norm={e['l2_norm']}, pooling={e['pooling']}, head={e['vector_head']}"
                      if "dimension" in e else f"오류\n```\n{e['error']}\n```"))
    lines += ["", "이 파일(result.md) 내용을 방글이에게 붙여넣어 주세요. "
              "임베딩 벡터와 체크포인트는 서버에만 둡니다."]
    (out / "result.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\n결과 폴더: {out}")

if __name__ == "__main__":
    main()
