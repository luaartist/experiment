# paper_track_router --- LaTeX draft

Reservoir-router paper draft: fixed-weight echo-state reservoir as an
attention substitute, DSP routing vector, EEG-derived cognitive taxonomy
transferred to ARC-AGI-3, and the multi-site (>=4 copies) 400-tree array as a
focal diagnostic of the games.

## Build

    pdflatex main.tex && pdflatex main.tex

Requires texlive with `geometry`, `amsmath`, `graphicx`, `booktabs`,
`microtype`, `natbib`, `hyphenat`, `lmodern`. Output: `main.pdf` (13 pages).

`figures/` is a relative symlink to `../mvp_paper_track_20260923/` (figure
batch generated under Wolfram 15.0.0; manifest pins frozen pole 0.825 and
recovery 7.206).

## Canonical numbers used (all audited in-repo)

- derived pole `p = (1 - 0.35) + 0.35*0.50 = 0.8250`, corridor
  `[0.7725, 0.9200]` (Wolfram-verified, `RESERVOIR_SYMBOLIC.wl`)
- fade to 5%: `ln(0.05)/ln(0.825) = 15.5726` steps; to 25%: `7.2063` steps
- C1-v2 gate FAIL: `Delta = -2.8142`, arms null 12.1634 > reservoir 11.2977 >
  profile 8.4835; Wilcoxon secondary `p = 1.5e-4`
- classifier candidates: `competition_winning_ensemble.pkl` (63,786,361 B,
  regression; 129-ch EEG front end) and `nrmse_optimized_baseline.pkl`
  (4,867,897 B) --- both treated as candidates under test, not defaults
- tree array: 400 trees (200 randomforest + 200 extratrees), 100 features,
  sites in {50, 100, 156, 250}; model `grok_400_trees.py` = 97,054,705 B

## Structure

`main.tex` + `s1a` (verbatim opening + hub diagram), `s1b` (novelty, EEG
bridge, corrections), `s2_system`/`s2b_findings` (body, I1--I6 ledger,
25-game sweep findings, park inversion), `s3_selection` (pre-registered
classifier selection protocol), `s4_tree_array` (>=4-site array as focal
diagnostic), `s5_isomorphism` (H-iso + falsifiers F1--F4), `s6_ledger`
(preregistration + claim ledger), `s789`, `appendix` (A--D).
