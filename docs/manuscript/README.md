# GridWater research manuscript and complete evidence supplement

[Read the manuscript](MANUSCRIPT.md) · [Evidence inventory](artifact_inventory.csv) · [Reference verification](references.json) · [Broader literature matrix](../research/novelty-review.csv)

The manuscript develops the supported empirical contribution: service-aware, whole-reservation, comparator-relative evaluation of energy–water scheduling. It cites EcoSchedAI and distinguishes power-capping gains from incremental scheduling gains. All results are simulations. Negative outcomes and missing raw corrective records are disclosed; novelty and the central risk-at-matched-service claim remain unestablished.

The main text contains six tables and five key figures. The searchable HTML supplement contains every CSV row, all 37 figure panels (including historical/corrected variants), research reports and the broader gap review. The ZIP retains all 279 evidence files, including CSV/LaTeX, PNG/SVG/PDF and available records/source manifests. Repeated rows and figures are not independent experiments. Restricted external raw datasets and third-party paper PDFs are not bundled.

## Rebuild documents without rerunning experiments

Install `python-docx` and `Pillow` in a document-only environment, then run:

```bash
python scripts/build_manuscript.py --output /absolute/path/to/document-output
```

For PDF, open the generated DOCX in Word or LibreOffice and export as PDF. PDF conversion and page-layout inspection are separate from numerical evidence reproduction. Scientific simulations are not rerun by this document builder.

Evidence snapshot: `c9c0ff8a12d1137a6ec51269d1181fda0d6cf85f`. Author declarations and affiliations require confirmation before submission. This is not a claim of Q1 acceptance or final confirmatory readiness.
