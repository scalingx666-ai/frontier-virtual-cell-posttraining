#!/usr/bin/env python3
"""FVCB-CellGemma verifier (Harbor tests/verify/run.py).

Multi-setting verifier for CellGemma post-training tasks (C1/G1/K1/T1).

  tests/settings.json              -> {"task_id", "settings": [{"id","input","golden","weight"}]}
  tests/inputs/<setting>.json      -> model input (perturbation + cell_context + baseline cell_sentence)
  tests/golden/<setting>.json      -> measured DE signature + reference scores
                                       (metric, k, up_genes, down_genes, gene_scores, ref_scores)

For each setting: run submission/infer.py, parse prediction.json, score against golden,
normalise the primary metric between mean-shift baseline (0) and split-half ceiling (1),
and average over settings.  Writes scalar reward to --reward-file and details to --metrics-out.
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

INFER_TIMEOUT = 1800
MIN_PRED_GENES = 10


def _u(x):
    return str(x).upper()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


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
        return load_json(out_path), None
    except Exception as e:  # noqa: BLE001
        return None, f"output is not valid JSON: {e}"


def parse_prediction(pred):
    """Accept {log2fc:{...}}, {up_genes,down_genes}, or {residual_sequence:'+G1 -G2 ...'}."""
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
    rs = pred.get("residual_sequence")
    if not scores and not (up or down) and rs is not None:
        toks = rs.split() if isinstance(rs, str) else [str(t) for t in rs]
        n = max(1, len(toks))
        for i, tok in enumerate(toks):
            tok = tok.strip()
            if not tok:
                continue
            sign = -1.0 if tok.startswith("-") else 1.0
            gene = _u(tok[1:] if tok[:1] in "+-" else tok)
            if not gene:
                continue
            s = sign * (n - i)
            prev = scores.get(gene)
            scores[gene] = s if prev is None or abs(s) > abs(prev) else prev
    if not scores and (up or down):
        for i, g in enumerate(up):
            scores[g] = 1.0 + (len(up) - i) / max(len(up), 1)
        for i, g in enumerate(down):
            scores[g] = -1.0 - (len(down) - i) / max(len(down), 1)
    return scores, up, down


def _pearson(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 3 or a.std() < 1e-12 or b.std() < 1e-12:
        return 0.0
    r = float(np.corrcoef(a, b)[0, 1])
    return 0.0 if not np.isfinite(r) else r


def _auroc(y, s):
    y = np.asarray(y, dtype=bool)
    s = np.asarray(s, dtype=float)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return 0.5
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def score_setting(golden, pred_scores, pred_up, pred_down):
    gs = {_u(k): float(v) for k, v in golden.get("gene_scores", {}).items() if isinstance(v, (int, float))}
    k = int(golden.get("k", 10))
    gold_up = [_u(x) for x in golden.get("up_genes", [])][:k]
    gold_down = [_u(x) for x in golden.get("down_genes", [])][:k]
    gold_de = sorted(set(gold_up) | set(gold_down))
    universe = sorted(gs)

    # PearsonDelta / DE Spearman on reference DE genes (missing predictions count as 0)
    if len(gold_de) >= 5:
        gv = [gs[g] for g in gold_de]
        pv = [pred_scores.get(g, 0.0) for g in gold_de]
        pearson_deg = _pearson(gv, pv)
        rho = spearmanr(gv, pv).statistic
        spearman_deg = 0.0 if (rho is None or not np.isfinite(rho)) else float(rho)
        deg_r2 = pearson_deg ** 2
    else:
        pearson_deg = 0.0
        spearman_deg = 0.0
        deg_r2 = 0.0

    y = np.array([1 if g in set(gold_de) else 0 for g in universe])
    s = np.array([abs(pred_scores.get(g, 0.0)) for g in universe])
    auroc = _auroc(y, s)

    if pred_up or pred_down:
        pred_de = set(pred_up[:k]) | set(pred_down[:k])
    else:
        up_pred = sorted([g for g in universe if pred_scores.get(g, 0.0) > 0], key=lambda g: -pred_scores.get(g, 0.0))[:k]
        down_pred = sorted([g for g in universe if pred_scores.get(g, 0.0) < 0], key=lambda g: pred_scores.get(g, 0.0))[:k]
        pred_de = set(up_pred) | set(down_pred)
    overlap = len(pred_de & set(gold_de)) / max(1, len(pred_de | set(gold_de)))

    common = [g for g in universe if g in pred_scores]
    return {
        "pearson_delta": round(pearson_deg, 4),
        "deg_r2": round(deg_r2, 4),
        "de_spearman_lfc": round(spearman_deg, 4),
        "auroc": round(auroc, 4),
        "topk_overlap": round(overlap, 4),
        "n_pred_genes": len(pred_scores),
        "n_common_genes": len(common),
    }


def setting_reward(metrics, golden):
    name = golden.get("metric", "pearson_delta")
    m = float(metrics.get(name, 0.0))
    refs = golden.get("ref_scores") or {}
    if "mean_shift" not in refs or "split_half" not in refs:
        return 0.0, name, m, None, None, "missing_ref_scores"
    lo = float(refs["mean_shift"])
    hi = float(refs["split_half"])
    if hi <= lo:
        return 0.0, name, m, lo, hi, "invalid_ref_scores"
    return float(np.clip((m - lo) / (hi - lo), 0.0, 1.0)), name, m, lo, hi, "calibrated"


def write_result(reward_file, metrics_out, payload):
    if reward_file:
        os.makedirs(os.path.dirname(os.path.abspath(reward_file)), exist_ok=True)
        with open(reward_file, "w", encoding="utf-8") as f:
            f.write(f"{payload['reward']:.4f}\n")
    if metrics_out:
        os.makedirs(os.path.dirname(os.path.abspath(metrics_out)), exist_ok=True)
        with open(metrics_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)


def fail(reward_file, metrics_out, reason, task_id=None):
    payload = {"reward": 0.0, "status": "gate_fail", "reason": reason, "task_id": task_id, "settings": []}
    write_result(reward_file, metrics_out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests-dir", required=True)
    ap.add_argument("--submission", required=True)
    ap.add_argument("--reward-file", default=None)
    ap.add_argument("--metrics-out", default=None)
    ap.add_argument("--infer-timeout", type=int, default=INFER_TIMEOUT)
    a = ap.parse_args()

    cfg = load_json(os.path.join(a.tests_dir, "settings.json"))
    task_id = cfg.get("task_id")
    settings = cfg.get("settings", [])
    sub = a.submission

    gates = []
    if not os.path.isdir(sub):
        gates.append("missing submission dir")
    if not os.path.exists(os.path.join(sub, "infer.py")):
        gates.append("missing submission/infer.py")
    if not any(os.path.exists(os.path.join(sub, x)) for x in ("adapter", "checkpoint", "weights", "model")):
        gates.append("missing model artifact (adapter/ or checkpoint/)")
    if not settings:
        gates.append("tests/settings.json has no settings")
    if gates:
        return fail(a.reward_file, a.metrics_out, "; ".join(gates), task_id)

    per = []
    for s in settings:
        sid = s["id"]
        golden = load_json(os.path.join(a.tests_dir, s["golden"]))
        t0 = time.time()
        pred, err = run_infer(sub, os.path.join(a.tests_dir, s["input"]), a.infer_timeout)
        if err:
            per.append({"id": sid, "status": "gate_fail", "reason": err, "reward": 0.0})
            continue
        scores, up, down = parse_prediction(pred)
        if len(scores) < MIN_PRED_GENES:
            per.append({"id": sid, "status": "gate_fail",
                        "reason": f"too few usable genes ({len(scores)} < {MIN_PRED_GENES})", "reward": 0.0})
            continue
        metrics = score_setting(golden, scores, up, down)
        r, mname, mv, lo, hi, calib = setting_reward(metrics, golden)
        per.append({"id": sid, "status": "ok", "weight": float(s.get("weight", 1.0)),
                    "reward": round(r, 4), "metric_name": mname, "metric_value": round(mv, 4),
                    "mean_shift": lo, "split_half": hi, "calibration": calib, "metrics": metrics,
                    "infer_elapsed_sec": round(time.time() - t0, 2)})

    ok = [x for x in per if x["status"] == "ok"]
    if not ok:
        return fail(a.reward_file, a.metrics_out, "all settings failed gates", task_id)
    wsum = sum(x["weight"] for x in ok) or 1.0
    reward = sum(x["reward"] * x["weight"] for x in ok) / wsum
    payload = {
        "reward": round(float(reward), 4), "status": "ok", "task_id": task_id,
        "placeholder": bool(cfg.get("placeholder", False)),
        "note": "placeholder settings carry no calibrated ref_scores; reward is 0 until real mean_shift / split_half anchors are provided",
        "n_settings": len(settings), "n_ok": len(ok), "settings": per,
    }
    write_result(a.reward_file, a.metrics_out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


if __name__ == "__main__":
    main()
