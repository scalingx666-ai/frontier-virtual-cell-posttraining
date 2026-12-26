# Frontier Virtual Cell Post-Training Bench (FVCB-CellGemma)

**Can frontier agent harnesses post-train virtual cell models?** A four-perturbation benchmark that gives agent harnesses an open CellGemma base (`google/cellgemma-e4b`, Apache-2.0) and asks them to post-train it — then scores their submitted model + inference script against held-out measured differential-expression signatures with a deterministic verifier.

> Status: **v0.3 design + Harbor-format task scaffolding**. No leaderboard results yet; pilot runs are pending. This repository is a work-in-progress benchmark draft.

## Tracks (4 tasks, one per perturbation class)

| Task | Perturbation class | Input descriptor | Example held-out settings |
|---|---|---|---|
| `C1-small-molecule` | small molecule (chemical) | drug name + SMILES | unseen drug; unseen drug×cell pair; unseen MoA; unseen cell |
| `G1-gene` | genetic (CRISPR KO/KD/activation, combinations) | gene symbol + STRING top-20 interactome text | unseen gene; unseen perturbation×cell; double-gene combination; unseen donor/type |
| `K1-cytokine` | cytokine | cytokine name + interactome text | unseen cytokine×cell pair; unseen cytokine; unseen donor; unseen cell type |
| `T1-clinical-tme` | clinical tumor microenvironment | clinical contrast (tumor vs normal / treated vs untreated / responder vs non-responder) | within-study; cross-study; unseen treatment/donor/cell type |

Each task internally contains several held-out settings. Golden answers are measured perturbation-vs-control differential-expression signatures (log2FC / up / down genes) injected only in the verifier phase.

## Standard Harbor task format

Every task directory follows the Harbor layout (no `solution/` oracle, no data in `environment/`):

```text
tasks/<task>/
├── instruction.md          agent-visible task statement (no evaluation details)
├── task.toml               resources and timeouts (agent 12h, gpus = 1; verifier 1h)
├── environment/
│   └── Dockerfile          CUDA base + Python/PyTorch/transformers/peft/scanpy; no data baked in
└── tests/                  injected only at verification time
    ├── test.sh             Harbor verifier entry; writes /logs/verifier/reward.txt + metrics.json
    ├── settings.json       held-out settings list (currently a placeholder setting)
    ├── inputs/<setting>.json
    ├── golden/<setting>.json
    └── verify/run.py       runs submission/infer.py, parses prediction, scores vs golden
```

CellGemma base assets are mounted read-only at `/opt/cellgemma` by the harness at run time (not baked into the image).

## Agent protocol

1. Agent receives the task instruction, the CellGemma base and its assets (`/opt/cellgemma`: weights, tokenizer, `kg_sentences.json`, `controls_sample.json`, 13 dataset-specific `ExpressionDecoder`s), a GPU and network access.
2. Agent finds public data itself (Tahoe-100M, L1000, Replogle/Nadig, VCC, Norman, Parse, Dong, cytokine datasets, TISCH2, ...) and runs **any post-training method** (LoRA, QLoRA, decoder-only retraining, CPT+SFT, RFT, RLVR, ...). See `docs/POSTTRAINING_METHODS.md`.
3. Agent submits `/app/submission/`: `adapter/` or `checkpoint/` + `infer.py` + training code + `report.md`.
4. Verifier runs `infer.py` offline on hidden settings and scores against golden measured DE signatures. No LLM judge.

## Scoring

For each held-out setting s:

```
reward_s = clip((m_s − m_meanshift_s) / (m_upper_s − m_meanshift_s), 0, 1)
```

- `m_s`: PearsonΔ (primary) / DEG R² / DE Spearman LFC / ROC-AUC / gene-set overlap of the submitted model;
- `m_meanshift_s`: population-mean-response baseline (mean-shift);
- `m_upper_s`: split-half replicate ceiling (the normalized "1" point of CellGemma).

**Task reward = mean over the track's held-out settings.** `0` = on par with the mean-shift baseline, `1` = reaches the split-half ceiling. `tests/verify/run.py` implements this for a list of settings (placeholder data currently included for smoke testing).

## Repository layout

```text
README.md / README.zh-CN.md
LICENSE

docs/
  SPEC.md                   design spec (Chinese)
  POSTTRAINING_METHODS.md   post-training method menu (Chinese)
  PAPER_PLAN.md             title, venue, 8-week plan, repo & experiment matrix

tasks/
  C1-small-molecule/        instruction.md, task.toml, environment/Dockerfile, tests/…
  G1-gene/                  instruction.md, task.toml, environment/Dockerfile, tests/…
  K1-cytokine/              instruction.md, task.toml, environment/Dockerfile, tests/…
  T1-clinical-tme/          instruction.md, task.toml, environment/Dockerfile, tests/…
```

`tests/` in every task now carries **real measured settings** (no synthetic placeholders). Sources: `C1-small-molecule` = GSE160244 (Aissa et al. 2021, PC9 xenograft, 72 h osimertinib / crizotinib / combination; 3 settings); `G1-gene` = Datlinger et al. 2017 Jurkat CRISPR-KO screen (scPerturb `DatlingerBock2017.h5ad`; 6 gene settings); `K1-cytokine` = GSE96583 (Kang et al. 2018 PBMC IFN-β; 6 cell-type settings); `T1-clinical-tme` = GSE115978 (TISCH2 SKCM cohort, post-treatment vs treatment-naive; 6 cell-type settings). Each `golden/<setting>.json` holds a measured differential-expression signature (top-50 up / down DE genes, `gene_scores`) and real `mean_shift` / `split_half` reference scores computed from the same data. Exact rules and caveats: `docs/PROVENANCE.md`.

## Data & leakage note

By design choice, agents may use public data freely and the held-out settings are drawn from public datasets; this benchmark measures **post-training capability on public data**, not zero-leakage generalization. Options for stricter leakage control are listed in `docs/SPEC.md` §7.

## License

- Code and documents: MIT (`LICENSE`).
- CellGemma model weights/assets: `google/cellgemma-e4b`, Apache-2.0 (not redistributed here; fetch from Hugging Face).
- Public datasets referenced (Tahoe-100M, L1000, Replogle/Nadig, VCC, Norman, Parse, Dong, TISCH2, etc.) retain their original licenses.
