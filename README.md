# Minimum empty-tray records for lot traceability in serial assembly with unequal batch sizes

Research data and code · **Minsu Jo, Namhyun Yoo, Beomseok Kim and Jinhong Yang**. Minsu Jo and Namhyun Yoo share first authorship. Correspondence to Jinhong Yang, Inje University, Gimhae-si, Republic of Korea (jinhong@inje.ac.kr).

[Download v1.1.0](https://github.com/JoMinsu-KU/lot-traceability/releases/download/v1.1.0/lot-traceability-v1.1.0.zip) · [Online Resource 1 (PDF)](revision_03/guide/Online_Resource_1.pdf) · [Supplementary analyses](revision_03/guide/Online_Resource_1.md) · [Source credits](#data-sources-and-reuse)

A supplier opens six cups of 50 sheets to assemble four stator cores of 71 sheets each. Which individual refill observations settle a traceability inquiry? The analysis distinguishes excluding additional destinations (P), establishing every proposed transfer (N) and determining all shipped quantities (Q).

![Records needed for each 120-second arrival alignment and offsets resolved under two selection policies](figures/arrival.png)

For the simulated run, two records suffice if the alignment is known at selection. A single set specified before alignment is known requires four records to cover the 120 integer offsets. These are alternative views of one run. Identifier loss on two physical lines is evaluated separately. Neither archive records verified tray depletion.

## Reproduce the current article

Use Python 3.12 with assertions enabled from the directory containing MANIFEST.sha256. Extract the entire release. The following check needs only the standard library. It verifies the supplied files, the stator bounds, additional clock and capacity results, anonymous cylinder histograms and 1,104 policy certificates. The basic check uses the deposited physical summaries.

~~~sh
python -B revision_03/reproduce.py
~~~

To produce exactly **five figure PDFs and five table CSVs** from the available summaries, use a new output directory outside the repository. No network is needed after installing the packages.

~~~sh
python -m pip install -r revision_01/requirements.txt
python -B revision_03/reproduce.py --output ../article
~~~

To retrieve the pinned PHME and CiP inputs, rerun the manufacturing analyses, generate schedules, solve the transportation and coverage programs and create the tables and figures, run the full option. Use a different new output directory.

~~~sh
python -B revision_03/reproduce.py --full --output ../article-full
~~~

The full option uses a temporary working copy. It needs network access and approximately 321 MiB for the PCB cache, plus temporary space. The PHME_DATA environment variable can specify a new cache directory. Calculations were checked on Windows with Python 3.12.7. Figure commands use Matplotlib 3.9.2 with DejaVu Sans. The deposited PDFs were rendered with FreeType 2.12.1. Other builds can change text placement. The raw controller files are not distributed. Reproduction of the stator case starts with the released anonymized times and sheet tokens.

## Locate a result

| Article item | Data, outputs and checks |
|---|---|
| Fig. 1 and Table 1 | [Procedure](figures/Fig1.pdf), [reference allocation](tables/Table1.csv), [anonymous records](revision_02/method/) |
| Fig. 2 and Table 2 | [Quantity intervals](figures/Fig2.pdf), [selected subsets](tables/Table2.csv), [one lot or all lots](revision_03/evidence/lot_minima.csv) |
| Fig. 3 and Table 3 | [Clock alignment](figures/Fig3.pdf), [integer grid](tables/Table3.csv), [continuous offsets](revision_03/evidence/phase_summary.csv), [tied choices](revision_03/evidence/fixed_choices.csv) |
| Fig. 4 and Table 4 | [Capacity](figures/Fig4.pdf), [order records](tables/Table4.csv), [joint design](revision_03/joint/design.md), [joint results](revision_03/joint/joint_summary.csv) |
| Table 5 | [Schedule comparison](tables/Table5.csv), [additional schedules](revision_01/validation/stress.csv), [optimality certificates](revision_03/evidence/policy_certificates.csv) |
| Fig. 5 | [Two physical datasets](figures/Fig5.pdf), [masking protocol](revision_02/fields/methods.md), [both single-query means](revision_03/evidence/cylinder_comparison.csv) |
| Additional analyses | [Hinges](runs/hinge_summary.csv), [board budgets](revision_01/field/board_budget.csv), [material change windows](revision_01/ocel/change_results.csv), [integer checks](revision_03/evidence/README.md) |

The five current figures are in [figures](figures/) and their generator is [figures.py](revision_03/artwork/figures.py). The monochrome panels use explicit values, line patterns, markers and hatching. Scripts in earlier directories preserve the original analysis sequence. Their old figure numbers do not apply to this version. Table 3 expands the shared 60-second row into six rows. A code such as 2356 means the observations immediately before B02, B03, B05 and B06.

The [offline viewer](revision_02/demo/stator.html) provides the original separate clock and capacity experiments. Download the archive and open the HTML file locally. For the new joint experiment see [the joint results](revision_03/joint/joint_summary.csv). Both sweeps reuse the same four simulated cores. The 49,920 joint settings include the nonbinding time conditions.

## Funding

This work was supported in part by the Institute of Information and Communications Technology Planning and Evaluation (IITP)—Innovative Human Resource Development for Local Intellectualization Program grant funded by Korean Government Ministry of Science and ICT (MSIT) under Grant (IITP-2026-RS-2024-00436773).

## Data sources and reuse

The stator files contain reduced counts and anonymized simulation times. The original line design and controller files remain local. Source identifiers used for scoring are withheld from the observer in the reconstruction. We supply retrieval scripts and aggregate results for the two physical manufacturing datasets.

- Heinisch M, Graves N, van der Aalst WMP (2024), [sOCEL 2.0 hinge production, version 1](https://doi.org/10.5281/zenodo.13638681). The original socel2_hinge.zip is supplied unchanged as review/hinge.zip, MD5 fe837d638e0e0788be67f076de1c3b2d. The archive and adapted hinge tables are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Giordano D, Trevisan M (2022), [PHME Data Challenge](https://github.com/PHME-Datachallenge/Data-Challenge-2022/tree/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec), European Conference of the Prognostics and Health Management Society. The PHME material and adaptations use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes include field projection, masking, counting and combining alerts. The original archives remain at source.
- Jourdan and colleagues, [CiP acquisition repository](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d). Only derived summaries and retrieval code are supplied. The original CSV and workbook files remain at source. Consult the repository for applicable terms.

These source-specific licenses apply to the identified materials. No additional permission to redistribute the original engineering files or cylinder source records is implied.
