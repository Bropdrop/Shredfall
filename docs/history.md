# What the Stasi pilot established

**SHREDFALL-STASI-001 · Evidence review · Sources checked 17 December 2026**

The e-Puzzler assembled material from real Stasi files with human assistance. The pilot failed to establish that the entire collection could be processed within the intended time and budget. Its designers already used a search hierarchy, several visual cues and human review. A useful follow-up must measure which correct joins disappear during pruning, how many false joins reach a reviewer and how many checked, catalogued sheets emerge from a working shift.

## Scope and outcomes

The [Bundesarchiv reconstruction FAQ][faq] estimates **400–600 million fragments representing 40–55 million sheets**. The archive reports more than 16,000 bags originally and roughly 15,500 remaining in its account of the pilot. These are rough inventory estimates. The surviving material was torn **by hand**. The archive says the finely machine-shredded material was disposed of in 1991 after inspection. A strip-shredder benchmark tests a different damage process.

| Milestone | Evidence and interpretation |
| --- | --- |
| 2003–2007 | A feasibility study preceded the contract of 29 March 2007. The 400-bag pilot was to evaluate prospects for completing the holdings in five years. The software target was automatic placement of at least 80% of **fragments**, with interactive work on the remainder. See [BStU report 8 §3.3.2][eighth], [federal audit §26.1][audit] and [Bundesarchiv 2023 p. 23][first]. |
| 2013–2014 | IPK demonstrated the basic process in autumn 2013. The [31 January 2023 archive release][release] dates the cost-driven scanning stop to the end of 2013. The FAQ says 2014 and the auditors say no scans from early 2014. The sources agree on the approximate cutoff. |
| Through 2016 | Staff of the former Federal Commissioner for the Stasi Records (BStU), with IPK support, worked on the scans. [BStU report 13 p. 30][thirteenth] records about 90,600 pages handed over digitally and on paper. The [archive release][release] rounds to 91,000. The [2023 report][first] qualifies the result as partial or complete material from **23 bags**. That is 5.75% of the planned bag count. The archive says the 80% automated target was never attained. |
| By 2021 | [BStU report 15 §3.7.3 p. 28][fifteenth] says cataloguing was complete and about 71,800 pages were available for use. It gives no basis to classify the difference from handover counts as matching errors. Sheets, imaged sides, delivered pages, accessible records and independently correct joins have different denominators. |
| 2021–2024 | Responsibility passed to the Bundesarchiv in June 2021. Reconstruction **and cataloguing** became explicit duties under [StUG §2(2) no. 10][law2]. The contracting authority terminated the old contract in January 2023. The [FAQ][faq] reports settlement of the contractual dispute on 15 May 2024, including a €470,000 payment. |
| Reporting period July 2023–June 2025 | The [Bundesarchiv 2025 report §4.6 p. 17][second] records an expression-of-interest process launched in June 2023 and discussions with IT and scanning firms, consortia and universities. It calls for a bounded operational pilot, envisages AI-assisted cataloguing, and reports no allocated budget for virtual reconstruction and the associated cataloguing at that date. It also records about 8,900 bags examined in detail and 1.73 million sheets manually restored from about 600 bags cumulatively. Manual selection favours simpler tears. |

The [Federal Court of Auditors, 18 April 2023, §§26.1–26.4][audit] judged the project a failure. The federal culture administration described a research project that yielded a negative result. The sources report no controlled pair-level error matrix, independent page truth set, comparable energy measurements or precise achieved automation percentage. The historical record cannot establish a speedup or accuracy advantage for Shredfall.

## How the IPK system worked

The main technical source is [Nickolay, Schneider and Zoberbier, *Przegląd Archiwalny IPN* 8 (2015), pp. 109–136][technical], an account of the Stasi workflow by IPK researchers. Page numbers below refer to the printed article. The [Fraunhofer catalogue][catalogue] also lists a German-language chapter. The article documents a design and field problems, without enough detail to reproduce all implementation choices.

1. **Preserve physical context** (pp. 113–118). Record provenance, processing unit, box and categories. Separate and gently flatten pieces, remove fasteners, space them to avoid segmentation mergers, place them in barcoded transparent carriers and scan both sides. A modified wide-format duplex scanner used two cameras and 660 × 597 mm sleeves.
2. **Check the acquisition** (pp. 115, 119–121). Detect missed or fused pieces, folds, debris, shadows and colour shifts. A second person rechecked each image. Handle unsuitable or very small pieces separately. Pair the two faces under one ID, import into a database and assign processing priorities.
3. **Reduce the search space** (pp. 115, 121–124). Work within a box first. Merge surviving pieces and partial assemblies from neighbouring boxes up a binary tree of virtual boxes. Within levels, form subsets by attributes such as paper colour and writing. Relax restrictions at the final level to recover candidates across subsets. Physical proximity was a prior. The authors report that fragments of one document can occur in different bags of the same provenance (p. 112).
4. **Match and merge** (pp. 124–127). Apply a permissive geometry screen, compare contours, test the resulting shape, then check image continuity across the join, including text lines, ruling and colour. Combine evidence into automatic merge, operator review or rejection. Feed partial assemblies back into matching.
5. **Correct, export and catalogue** (pp. 115–116, 126–131). Operators could detach erroneous pieces and adjust positions. All reconstructions went through manual quality assurance. Deliverables included separate layered PDF/A files for each face, JPEG 2000 images, optional tear boundaries and fragment numbers, XMP metadata and linked printouts. [BStU report 12 pp. 32–33][twelfth] describes archival arrangement and appraisal after technical assembly.

Related work illustrates how easily results can be misattributed. [Pöhler, Schneider and Nickolay][strip] describe dynamic-programming context matching for **machine-cut strips**. [Pöhler et al.][aso] represent content with distributions of foreground and colour categories. Neither publication establishes the exact implementation of every Stasi filter. IPK's [2019 IWO announcement][iwo] describes later high-fidelity scanning technology used for samples in a different collection. Its throughput under Stasi conditions remains to be tested.

## Operational and computational limits

| Failure mechanism | Consequence for an experiment |
| --- | --- |
| Fibres pull away, fray or shear. Mating surfaces can have gaps or local overlap (pp. 111–112). | Exact complementary edges give optimistic results. Use physical tears, unknown angles, scale and duplex registration shifts in a separate test. Expose unresolved source layers wherever both claim a pixel. |
| Documents torn in stacks have almost identical contours. Repeated forms and blank margins offer little contrary evidence (pp. 111, 127–129). | Include hard negatives from adjacent sheets torn together. Report wrong-sheet merges and abstentions on these separately. Even locally convincing joins can disagree on pagination. The 2015 article reports no text recognition in that version. |
| One sheet can contain faded areas, multiple inks and later annotations. Hundreds of uniform sheets may form one cluster. | Hard partitioning can destroy recall. Measure surviving true neighbours after each filter, candidate count tails and the cost of widening. Time a homogeneous batch alongside mixed ones. |
| Missing pieces, incorrect segmentation and mistaken early merges propagate through repeated assembly. | Retain reversible hypotheses and unchanged scans. Independently replay placements and test the complete component for contradictions. Audit rejected cases as well as accepted ones. |
| Pair enumeration inside residual groups remains expensive. | For disjoint groups of sizes *mᵢ* a single unordered all-pairs pass examines Σ *mᵢ*(*mᵢ* − 1)/2 pairs. A dominant group can still make this quadratic. Repeated passes add work. The actual IPK operation count remains unknown. |

A single unfiltered pass over 400–600 million fragments would have about **8 × 10¹⁶ to 1.8 × 10¹⁷** unordered pairs. IPK already avoided treating the whole archive as one undifferentiated puzzle. An exhaustive baseline on a small, identical input measures the effect of a new retrieval scheme. It cannot stand in for a timed e-Puzzler run.

### What the costs support

- [BStU report 8][eighth] records €6.3 million initially authorised. The [audit][audit] quotes a rounded €6 million provision and approximately **€17 million in total virtual project expenditure** since 2007 at audit time. The [FAQ][faq] reports about **€6.5 million paid to IPK or Fraunhofer**. Budget, total expenditure, contractor payments and the later legal settlement have different scopes. Adding them would double count or mix periods.
- The [archive release][release] explicitly names cost as the reason scanning stopped. The [audit][audit] and [BStU report 15][fifteenth] identify image fidelity and volume as simultaneous constraints. The [IPK article][technical] describes individual handling, sleeve cleaning and replacement, air filtration, duplex capture and two-person scan checks. These sources give no defensible isolated scan tariff or measured seconds per fragment. Dividing the project budget by pages would price research, delays and staffing as scanner time.
- A later **concept** anticipated roughly 50 bags per year with a 160-bag trial ([report 13 p. 30][thirteenth]). At that nominal rate, 15,500 bags would take about 310 years on one such operation. This was an intended cataloguing aid. The calculation assumes equal bags and continuous output and supplies no evidence of achieved throughput.
- A pilot should time separation, loading, scanning, retries, return to storage, review, correction and cataloguing separately. Measure energy at the wall and account for idle capacity. Ask for anonymised operating logs, median and upper-tail service times and rejected-scan counts before assigning production prices. Moving the matching code to more machines only accelerates the compute portion.

## Availability and lawful collaboration

**Access finding.** This search located no authorised, high-resolution set of paired raw Stasi fragments with an independent placement key for this experiment. No restricted material was obtained, sent to a model or used for benchmarking. The conclusion is bounded by the catalogues searched.

| Resource checked | What was found |
| --- | --- |
| [Bundesarchiv FAQ][faq], [manual reconstruction photographs][photos] and activity reports | Inventory, examples of work in progress, aggregate counts and delivery formats. The photographs carry source credits. The pages do not provide a labelled corpus or research licence for the pilot scans. |
| Stasi Mediathek searches for [Schnipsel][snips], [ePuzzler][ep], [zerrissen][torn] and [Rekonstruktion][reco] | The first two returned zero results at lookup. Broader terms returned media records, including unrelated uses of reconstruction. The reviewed results supplied no suitable raw scan release. |
| [Fraunhofer Publica][catalogue], [OpenAlex][oa] and DataCite Dataset searches for [Stasi with fragment terms][dt], [torn documents][dt2] and [shredded documents][dt3] | Publications and unrelated or surrogate datasets. Published illustrations, synthetic handwriting and cross-cut pieces do not establish permission to use Stasi scans. See the [dataset review](datasets.md) and [bundled historical surrogate](../data/README.md). |

[StUG §32][law32] defines eligible research purposes and categories. A generic software test does not establish eligibility. Under [§33(5)][law33], research inspection of records that have yet to be archivally processed is barred. Under §33(4), copies supplied under that procedure cannot be repurposed or passed to others. A signed application for eligible, processed material is distinct from any archive-controlled technical project. The [research guidance][research] covers applications, privacy safeguards, fees and publication restrictions. Any future work requires the archive's assessment of legal basis, authorisations, processing environment, retention and release.

The [German concept note](kooperation.md) proposes a first trial on expendable facsimiles only. Route an exploratory inquiry through the [Stasi-Unterlagen-Archiv form][contact] under *Forschung*. Possible counterparts include [AR for holdings, AU for research use and VF for source research][departments]. Procurement follows the [central procurement office's published procedures][procurement]. The 2023 expression of interest establishes prior consultation only. No current tender, invitation, permission or endorsement is assumed.

[faq]: https://www.bundesarchiv.de/stasi-unterlagen-archiv/rekonstruktion/
[release]: https://www.bundesarchiv.de/presse-und-medien/pressemitteilung/neuer-anlauf-fuer-virtuelle-rekonstruktion-zerrissener/
[photos]: https://www.bundesarchiv.de/nachricht/rekonstruktion-von-stasi/
[audit]: https://bundesrechnungshof.de/berichte/rekonstruktion-zerrissener-stasi-unterlagen-bislang-gescheitert-hohe-kosten-und-seit-fast-drei-jahrzehnten-kein-fortschritt
[eighth]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/bstu_08-taetigkeitsbericht_2007.pdf
[twelfth]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_12.pdf
[thirteenth]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_13_barrierearm.pdf
[fifteenth]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_15_barrierearm.pdf
[first]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_2023_barrierefrei.pdf
[second]: https://www.bundesarchiv.de/assets/bundesarchiv/de/Publikationen/TB_2025_barrierefrei.pdf
[technical]: https://czasopisma.ipn.gov.pl/index.php/pa/article/download/2119/1913
[catalogue]: https://publica.fraunhofer.de/handle/publica/243997
[strip]: https://doi.org/10.1007/978-1-4471-4763-3_8
[aso]: https://doi.org/10.1109/ISPA.2015.7306048
[iwo]: https://www.ipk.fraunhofer.de/de/medien/presseinformationen/20190806-neuer-einsatz-fuer-den-epuzzler.html
[law2]: https://www.gesetze-im-internet.de/stug/__2.html
[law32]: https://www.gesetze-im-internet.de/stug/__32.html
[law33]: https://www.gesetze-im-internet.de/stug/__33.html
[research]: https://www.bundesarchiv.de/im-archiv-recherchieren/stasi-unterlagen-einsehen/forschung-und-medien/
[contact]: https://www.bundesarchiv.de/kontakt/kontaktformular-stasi-unterlagen-archiv/
[departments]: https://www.bundesarchiv.de/das-bundesarchiv/organisation/abteilungen/
[procurement]: https://www.bundesarchiv.de/zentrale-vergabestelle/
[snips]: https://www.stasi-mediathek.de/suche/?tx_dreipcbstumediathek_mediathek%5Bq%5D=Schnipsel
[ep]: https://www.stasi-mediathek.de/suche/?tx_dreipcbstumediathek_mediathek%5Bq%5D=ePuzzler
[torn]: https://www.stasi-mediathek.de/suche/?tx_dreipcbstumediathek_mediathek%5Bq%5D=zerrissen
[reco]: https://www.stasi-mediathek.de/suche/?tx_dreipcbstumediathek_mediathek%5Bq%5D=Rekonstruktion
[oa]: https://api.openalex.org/works?search=epuzzler&per-page=45
[dt]: https://api.datacite.org/dois?query=%22stasi%22%20AND%20fragment*&resource-type-id=dataset&page%5Bsize%5D=40
[dt2]: https://api.datacite.org/dois?query=%22torn%20documents%22&resource-type-id=dataset&page%5Bsize%5D=40
[dt3]: https://api.datacite.org/dois?query=%22shredded%20documents%22&resource-type-id=dataset&page%5Bsize%5D=40
