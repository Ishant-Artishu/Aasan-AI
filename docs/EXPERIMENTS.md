# Evaluating a 400-guest wedding

The question is whether placing the same 20 empty seats differently changes how many guests must move. A plan earns a verified recovery only when the solver returns a feasible assignment, the independent validator passes and the number of existing guests changing tables fits the agreed limit. The measurements below use five moves per disruption.

## Recorded Sharma demo

The [dashboard](assets/dashboard.webp) and [comparison](assets/comparison.webp) show 9 of 11 verified recoveries for the heated-zone reserve and 7 of 11 for comfort-first. Both plans failed the T01 closure and its combined wheelchair-arrival case at this limit. The heated-zone plan traded a higher starting preference penalty for wider coverage.

The [snapshot](../benchmarks/evidence/sharma.json) records the displayed totals and estimates individual moves from the bars. It is separate from the event certificate. The dashboard comparison uses a plan-relative separation challenge. The local tests below use a fixed pair for each split.

## Local experiments

The runner generated six synthetic guest lists, each with 400 guests and 420 seats. Each batch used three seeds, five candidate strategies, a 15-second limit per planning call and a four-second limit per recovery. A single candidate receives the same planning time allowance as the comfort-first comparator. RAPID considers multiple candidates and therefore uses more total compute.

| Selection design | Seeds | Split | Comfort-first | RAPID |
|---|---|---|---:|---:|
| One individual heater outage, H1 | 2026–2028 | Used to select | 25/33 | 27/33 |
| One individual heater outage, H1 | 2026–2028 | Held out | 16/27 | 14/27 |
| Three separate heater outages | 2029–2031 | Used to select | 30/39 | 35/39 |
| Three separate heater outages | 2029–2031 | Held out | 15/27 | 18/27 |

In the first batch, RAPID lost two held-out cases on seed 2026, both involving H3. For seed 2028 it selected the baseline itself, so both columns use the same observations. In the second batch the three extra recoveries came from the same type of disruption, six arrivals during an H3 failure. RAPID moved 2, 3 and 4 existing guests. Comfort-first moved 7, 6 and 10.

The runner excludes a duplicate wheelchair case. In the three-zone batch it replaces the H3-only holdout with two arrivals during an H2 failure, since H3 alone already appears in selection. The changed guest lists and one changed holdout prevent a causal comparison across batches. Scenarios from the same wedding are related observations.

[First batch JSON](../benchmarks/evidence/results.json) · [Second batch JSON](../benchmarks/evidence/zones/results.json) · [126 paired rows](../benchmarks/evidence/paired_cases.csv) · [Earlier baseline study](https://github.com/Ishant-Artishu/Aasan-AI/blob/bd0c54864ed8c838433030a4b961e48cb4b8689a/docs/EXPERIMENTS.md)

## Reproduce the runs

After the [test setup](../README.md#test-and-reproduce), run the following from the repository root. These jobs run locally. Choose new output directories for additional trials. The runner refuses to replace an existing results file.

```powershell
.\.venv\Scripts\python.exe benchmarks/paired_run.py --seeds 2026 2027 2028 --out benchmarks/replay-H1
.\.venv\Scripts\python.exe benchmarks/paired_run.py --seeds 2029 2030 2031 --all-zones --out benchmarks/replay-zones
```

The included [HTML explorer](../benchmarks/AASAN_evidence.html) reads embedded observations and works offline. Change the move limit to rescore recorded assignments. This does not rerun the optimizer or update a certificate. Run `python benchmarks/render_evidence.py` to regenerate the supplied HTML and CSV from the saved evidence. Review the narrative before substituting any new results. Solver scheduling and time limits can change both assignments and coverage between runs.

## Full 400-guest workflow test

```powershell
$env:AASAN_SCALE_TEST = "1"
try {
    .\.venv\Scripts\python.exe -m pytest -q backend/tests
} finally {
    Remove-Item Env:AASAN_SCALE_TEST
}
```

This enables the opt-in full demo test. It checks that all 400 assignments are present, validation passes and the certificate refers to the selected plan. The cloud tests simulate AWS services. Model calls use a mock. The tests cannot verify a particular account’s IAM policies or live model availability.
