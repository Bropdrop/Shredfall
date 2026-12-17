# What would archive-scale reconstruction cost?

Sources and indicative prices checked 17 December 2026.

**The case for a controlled pilot is stronger than the case for a rollout.** At the midpoint, handling and review alone cost about €184 million. Even free matching would leave almost the entire €277 million programme bill in place. The largest uncertainties concern safe physical throughput, the number of rejected proposals and how long it takes an archivist to decide. There is no measured acceptance rate for authentic holdings in this study.

## Ten-year scenarios

The [Bundesarchiv](https://www.bundesarchiv.de/stasi-unterlagen-archiv/rekonstruktion/) estimates 400–600 million pieces from 40–55 million sheets. We pair the endpoints and midpoints for planning. Their correlation is unknown. The costing unit is one physical sheet with both sides recorded, counted once if correctly reconstructed and accepted. A partial join, a proposed sheet and an accepted sheet have different denominators.

| Operating assumptions | Correctly accepted share of sheets | 400M pieces, 40M sheets | 500M, 47.5M | 600M, 55M | €/accepted sheet at midpoint |
|---|---:|---:|---:|---:|---:|
| Assisted | 80.75% | €134M | €161M | €188M | €4.20 |
| Planning | 63% | €228M | €277M | €326M | €9.25 |
| Difficult | 33.75% | €619M | €756M | €893M | €47.16 |

These are conditional scenarios in constant euros, with ten years of production plus five years of full-volume storage. No probabilities, quotes or funding decisions attach to them. The assisted case requires five-second handling, denser trays, faster review and higher yield **together**. The difficult case allows 30-second handling, more rescans, less compression, more exceptions and a lower acceptance rate. Neither case bounds the risk. With zero correct acceptances, cost per recovered sheet is undefined.

### Midpoint planning case

| Work | € million | Throughput or resource requirement |
|---|---:|---|
| Physical handling | 75.00 | 115 full-time equivalents (FTE) to prepare, identify, place and return 50M pieces/year |
| Scanning | 22.87 | 23.3 operator FTE, 24 stations, 2.70M tray cycles/year including retakes |
| Computation | 0.011 | 133,681 CPU core-hours and 1,736 GPU-hours over ten years under the assumed rates |
| Archivist verification | 108.58 | 115.2 FTE for 33.25M proposals, repeat readings and 47.5M additional triage cases |
| Preservation storage | 62.24 | 45.1 PB of raw capture, 103.7 PB retained across three copies after overhead and compression |
| Setup and support | 8.00 | €3M setup plus €0.5M/year during production |
| **Total** | **276.70** | **29.925M correctly accepted sheets, €0.55 per input piece** |

The target needs about 253 direct operating FTE plus support staff. The implied aggregate raw ingest during productive shifts is **864 MB/s** before replication and bursts. Ten stations at 1,450 productive hours/year would take 23.3 years for scanning alone at this workload. A 50-person handling team would need 23.0 years. Those slower schedules require repricing storage and staffing. The model assumes parallel stages with no ramp-up or queueing.

For scale, the [13th BStU report, §3.7.2, p. 30](https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_13_barrierearm.pdf) described a *concept* for about 50 bags/year. Processing 15,500 bags in ten years would require 31 times that throughput across all sites, with substantial variation between bags. The [federal audit, item 26](https://bundesrechnungshof.de/berichte/rekonstruktion-zerrissener-stasi-unterlagen-bislang-gescheitert-hohe-kosten-und-seit-fast-drei-jahrzehnten-kein-fortschritt) discusses roughly €17M spent on the earlier research project. Its scope includes development. Dividing it by pilot output would give a misleading production price. No isolated historical scan cost was established.

## Inputs, arithmetic and evidence

[scenarios.json](scenarios.json) gives all editable rates and workloads. The following assumptions require local confirmation.

* **People.** German [Eurostat labour costs](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/lc_lci_lev?geo=DE&unit=EUR&time=2024) for 2024, compensation plus taxes less subsidies (`D1_D4_MD5`), were €44.80/h for public administration (`O`) and €54.50/h for professional services (`M`). Use €45/h for handling and scanner work, €65/h for specialist review and 1,450 productive hours/FTE-year. Allow 12 seconds of handling per piece. Tray transport, turning, capture and QC belong to the scan operator. All times require a conservation-approved time study.
* **Capture.** The [IPK account, pp. 117–121](https://czasopisma.ipn.gov.pl/index.php/pa/article/download/2119/1913) describes carriers and two cameras. Our costing uses a different, hypothetical two-pass A2 carrier. The [Zeutschel OS Q2 specification](https://www.zeutschel.de/en/produkte/os-q2-2/) gives about five seconds per A2 exposure at 600 ppi and maximum consumption of 440 W. Budget 20 pieces per carrier, 8% additional cycles, 35 seconds per cycle beyond the two exposures, 450 W at the station, €0.15 supplies/cycle and €15,000 per station-year for equipment and maintenance. Retakes reuse the carrier. This budgets only one operator. A second check of every tray taking 15 seconds would add 112,500 hours, or €5.06M at the midpoint. Registration accuracy, safe turning, dust, jams and tray loading need physical tests.
* **Preservation.** Multiply cycles by two faces, 420 × 594 mm, (600/25.4)² pixels/mm² and six bytes/pixel for RGB16 masters, including retakes. Add 15% for masks, records and derivatives, multiply by three copies and divide by 1.5 for assumed lossless compression. Linear acquisition gives five full-volume years during production plus five thereafter. Use €5/TB-month including power, with decimal units. For context a [commodity BX41 listing](https://www.hetzner.com/storage/storage-box/) showed €40.60/month before VAT for 20 TB. That price does not establish preservation service costs or authorize an external service.
* **Processing.** Per fragment budget 0.45 core-seconds for extraction, indexing and verification, plus 32 expensive rescoring operations at 0.01 core-seconds each. Reserve 0.2 GPU-seconds on 5% of fragments for optional local multimodal scoring. Divide active hours by 80% distributed efficiency. At 70% utilization, three cores and one shared accelerator suffice on **arithmetic alone** in this scenario. Data movement, working memory, redundancy and peaks can require much more. Assume internal compute charges of €0.05/core-hour and €2/GPU-hour excluding power. These are hypotheses for a future system. The current engine runs on CPU and its cheap geometry comparisons differ from the modeled full-resolution rescoring.
* **Verification.** Propose sheets for 70% of originals. Assume 90% of proposals are correct and accepted. Charge 120 seconds for each proposal including rejections, a second reading on 15% and one additional 30-second triage per original sheet. The true number of reviewable components per sheet is unknown. Neither hypothetical acceptance nor software verification confers archival status.
* **Energy.** Use [Eurostat Germany, non-household electricity, 2024 H2](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_pc_205?geo=DE&currency=EUR&time=2024), all bands excluding VAT and recoverable taxes (`TOT_KWH`, `X_VAT`), €0.2045/kWh. Assume 18 W/core, 350 W/GPU and a facility multiplier of 1.4 for IT. For online disks allow 0.5 W/TB before that multiplier, versus 0.305 W/TB idle for a [20 TB HC560, p. 2](https://documents.westerndigital.com/content/dam/doc-library/en_us/assets/public/western-digital/product/data-center-drives/ultrastar-dc-hc500-series/data-sheet-ultrastar-dc-hc560.pdf). The midpoint estimates 6.36 GWh storage, 152 MWh scanning and 4.2 MWh processing. Storage power is already in its price. This partial footprint omits offices, transport, embodied emissions and workstation energy.

The model excludes inflation, discounting, VAT adjustments, premises, restoration of damaged originals, full cataloguing, access review, litigation, preservation after the costing horizon and research overruns. Cataloguing is part of the [statutory task](../docs/history.md). The model ends at reconstruction and acceptance. One more five-minute cataloguing step per accepted sheet at €65/h would add about €162M at the midpoint.

## What could change the decision?

At 500M pieces, [one-at-a-time sensitivity tests](outputs/sensitivity.csv) show that one extra second per piece adds **€6.25M**. One extra minute per review adds **€41.42M**. Halving the proposal rate reduces the bill but raises cost to **€15.72** per accepted sheet. Doubling the storage rate adds €62.24M. A hypothetical €10 ceiling per accepted sheet would require 27.67M correct acceptances at the midpoint spend, about 83.2% of 33.25M proposals.

Exhaustive matching would require roughly 1.25 × 10¹⁷ unordered fragment pairs. Even one microsecond per pair consumes about 3,960 core-years. A sparse shortlist changes that calculation. Cutting the planning shortlist from 32 to 8 saves only €2,298 if quality holds. A tiny loss of accepted sheets can erase the gain. Even 100× CPU work costs under €0.75M here. Local multimodal scoring on every piece adds about €69,300 over selective use before integration and testing. A one-second reduction per review would save roughly €690,000, provided independent blind trials show no extra errors.

Distribute independent acquisition batches inside the approved environment. Track known cross-batch neighbors and test an overflow search to measure losses from partitioning. Measure on a stratified pilot from difficult and easy material, including repeated forms. Record touches, safe tray capacity, rejections, second readings, bytes retained and power at the wall. Require conservator sign-off, an error budget, a funded capacity plan and blinded review against independently known placements before considering scale. No result here demonstrates economic viability for real holdings.

## What the executed benchmark tells us

The [million-fragment trial](../results/scale-1000000.json) used **55.91 CPU-seconds** across solving and verification, 56.90 seconds elapsed. Of 67,204 surrogate pages, 64,387 had all surviving pieces correctly placed in a single uncontaminated component. The rate model puts those CPU-seconds at €0.00086 and 0.39 Wh including facility overhead. No power meter reading was available.

The same run queued 70,187 components including singletons. Even a uniform, hypothetical two minutes per component implies 2,340 hours or €152,072 of review. That works out to €2.36 per software-graded complete surviving set including processing, before capture or preservation. This is a workload illustration. No archivist approved these pages. The [five-scale cost table](outputs/benchmarks.csv) records the counts and denominators for every scale.

## Reproduce

Run from the repository root with Python and the standard library.

```sh
python economics/model.py
python economics/model.py --benchmarks results/scale-*.json
python -m unittest discover -s tests -p test_economics.py
```

The first command writes [archive.csv](outputs/archive.csv) and [sensitivity.csv](outputs/sensitivity.csv). The second additionally writes `outputs/benchmarks.csv` from independently checked runs, including the gate outcome and original report SHA-256. The costing script consumes the recorded verdict. Run the benchmark verifier to check underlying evidence. Supply a modified file via `--config` and a new directory via `--output` for alternative assumptions.

Benchmark time and peak RSS cover solving and independent verification, excluding surrogate generation. Estimated compute cost uses their measured CPU time with the planning power and core rates. The benchmark CSV includes the 1.4 facility multiplier in its energy estimate, whereas stage JSON gives active core energy alone. The denominator counts uncontaminated, correctly placed surviving sets of multiple pieces. Missing source material remains missing. An extra column prices one 120-second reading of every component including singletons. No such human readings took place. The small grayscale surrogate tiles cannot calibrate high-resolution ingestion, true archive yield, hardware power or review throughput. The archive calculations therefore keep those assumptions separate.
