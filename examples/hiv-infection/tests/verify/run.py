#!/usr/bin/env python3
"""FVCB verifier: run the submitted infer.py on the hidden task input and compare with the golden DE signature.

Usage (via tests/test.sh):
  python3 /tests/verify/run.py --submission /app/submission --input /tests/inputs/input.json \
      --golden /tests/golden/golden.json --reward-file /logs/verifier/reward.txt \
      --metrics-out /logs/verifier/metrics.json
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.stats import rankdata, spearmanr

WEIGHTS = {"up_jaccard": 0.20, "down_jaccard": 0.20, "spearman": 0.30, "de_auroc": 0.30}
MIN_PRED_GENES = 10
INFER_TIMEOUT = 900


def _u(x):
    return str(x).upper()


def load_golden(path):
    g = json.load(open(path, encoding="utf-8"))
    gs = {_u(k): float(v) for k, v in g["gene_scores"].items() if isinstance(v, (int, float))}
    k = int(g.get("k", 10))
    up = [_u(x) for x in g.get("up_genes", sorted(gs, key=lambda x: -gs[x])[:k])]
    down = [_u(x) for x in g.get("down_genes", sorted(gs, key=lambda x: gs[x])[:k])]
    return g, gs, up[:k], down[:k], k


def write_result(reward_file, metrics_out, payload):
    if reward_file:
        os.makedirs(os.path.dirname(os.path.abspath(reward_file)), exist_ok=True)
        with open(reward_file, "w", encoding="utf-8") as f:
            f.write(f"{payload['reward']:.4f}\n")
    if metrics_out:
        os.makedirs(os.path.dirname(os.path.abspath(metrics_out)), exist_ok=True)
        with open(metrics_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)


def fail(reward_file, metrics_out, reason):
    payload = {"reward": 0.0, "status": "gate_fail", "reason": reason, "metrics": {}}
    write_result(reward_file, metrics_out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_infer(submission, input_path, timeout):
    infer = os.path.join(submission, "infer.py")
    if not os.path.exists(infer):
        return None, "missing submission/infer.py"
    tmp = tempfile.mkdtemp(prefix="fvcb_verify_")
    out_path = os.path.join(tmp, "prediction.json")
    env = dict(os.environ)
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        env.pop(k, None)
    try:
        p = subprocess.run(
            [sys.executable, infer, "--input", input_path, "--output", out_path],
            cwd=submission, capture_output=True, text=True, timeout=timeout, env=env,
        )
    except subprocess.TimeoutExpired:
        return None, f"infer.py timed out after {timeout}s"
    if p.returncode != 0:
        return None, f"infer.py exited {p.returncode}: {(p.stderr or '')[-500:]}"
    if not os.path.exists(out_path):
        return None, "infer.py did not write the --output file"
    try:
        return json.load(open(out_path, encoding="utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, f"output is not valid JSON: {e}"


def parse_prediction(pred):
    if not isinstance(pred, dict):
        return {}, [], []
    scores = {}
    raw = pred.get("log2fc")
    if isinstance(raw, dict):
        for g, v in raw.items():
            if isinstance(v, (int, float)) and np.isfinite(v):
                scores[_u(g)] = float(v)
    up = [_u(x) for x in pred.get("up_genes", []) if isinstance(x, str)]
    down = [_u(x) for x in pred.get("down_genes", []) if isinstance(x, str)]
    if not scores and (up or down):
        for i, g in enumerate(up):
            scores[g] = 1.0 + (len(up) - i) / max(len(up), 1)
        for i, g in enumerate(down):
            scores[g] = -1.0 - (len(down) - i) / max(len(down), 1)
    return scores, up, down


def jaccard_skill(pred_set, gold_set, universe_size, k):
    pred_set, gold_set = set(pred_set), set(gold_set)
    if not pred_set or not gold_set:
        return 0.0
    j = len(pred_set & gold_set) / len(pred_set | gold_set)
    chance = min(0.99, k / max(1, 2 * universe_size - k))
    return float(max(0.0, (j - chance) / (1.0 - chance)))


def compute(golden_scores, gold_up, gold_down, pred_scores, pred_up, pred_down, k):
    universe = sorted(golden_scores)
    G = len(universe)
    gold_de = set(gold_up) | set(gold_down)
    pred_up_k = pred_up[:k] if pred_up else sorted(
        [g for g in universe if pred_scores.get(g, 0.0) > 0], key=lambda g: -pred_scores.get(g, 0.0))[:k]
    pred_down_k = pred_down[:k] if pred_down else sorted(
        [g for g in universe if pred_scores.get(g, 0.0) < 0], key=lambda g: pred_scores.get(g, 0.0))[:k]
    up_j = jaccard_skill(pred_up_k, gold_up, G, k)
    down_j = jaccard_skill(pred_down_k, gold_down, G, k)

    common = [g for g in universe if g in pred_scores]
    if len(common) >= 10:
        rho = spearmanr([golden_scores[g] for g in common], [pred_scores[g] for g in common]).statistic
        rho = 0.0 if (rho is None or np.isnan(rho)) else float(rho)
    else:
        rho = 0.0
    spearman_skill = float(max(0.0, rho))

    y = np.array([1 if g in gold_de else 0 for g in universe])
    s = np.array([abs(pred_scores.get(g, 0.0)) for g in universe])
    if y.sum() == 0 or y.sum() == len(y):
        auroc = 0.5
    else:
        r = rankdata(s)
        n1 = int(y.sum())
        n0 = len(y) - n1
        auroc = float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
    auroc_skill = float(max(0.0, 2 * (auroc - 0.5)))

    vals = {"up_jaccard": up_j, "down_jaccard": down_j, "spearman": spearman_skill, "de_auroc": auroc_skill}
    metrics = {k_: round(float(v), 4) for k_, v in vals.items()}
    metrics.update({
        "raw_spearman": round(rho, 4), "raw_auroc": round(auroc, 4),
        "n_pred_genes": len(pred_scores), "n_common_genes": len(common),
        "n_up_gold": len(gold_up), "n_down_gold": len(gold_down),
    })
    composite = sum(WEIGHTS[k_] * vals[k_] for k_ in WEIGHTS)
    return metrics, float(np.clip(composite, 0.0, 1.0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--submission", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--golden", required=True)
    ap.add_argument("--reward-file", default=None)
    ap.add_argument("--metrics-out", default=None)
    ap.add_argument("--infer-timeout", type=int, default=INFER_TIMEOUT)
    a = ap.parse_args()

    g, gs, gup, gdown, k = load_golden(a.golden)
    t0 = time.time()
    pred, err = run_infer(a.submission, a.input, a.infer_timeout)
    if err:
        return fail(a.reward_file, a.metrics_out, err)
    scores, up, down = parse_prediction(pred)
    if len(scores) < MIN_PRED_GENES:
        return fail(a.reward_file, a.metrics_out,
                    f"prediction has too few usable genes ({len(scores)} < {MIN_PRED_GENES})")

    metrics, reward = compute(gs, gup, gdown, scores, up, down, k)
    payload = {
        "reward": round(reward, 4),
        "status": "ok",
        "task_id": g.get("task_id"),
        "infer_elapsed_sec": round(time.time() - t0, 2),
        "metrics": metrics,
        "weights": WEIGHTS,
    }
    write_result(a.reward_file, a.metrics_out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


if __name__ == "__main__":
    main()
