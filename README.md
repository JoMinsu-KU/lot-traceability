# Minimum empty-tray records for lot traceability in serial assembly with unequal batch sizes

Research data and code · **Minsu Jo, Namhyun Yoo, Beomseok Kim and Jinhong Yang**. Minsu Jo and Namhyun Yoo share first authorship. Correspondence to Jinhong Yang, Inje University, Gimhae-si, Republic of Korea (jinhong@inje.ac.kr).

[Download v1.3.0](https://github.com/JoMinsu-KU/lot-traceability/releases/download/v1.3.0/lot-traceability-v1.3.0.zip) · [Online Resource 1 (PDF)](revision_03/guide/Online_Resource_1.pdf) · [Supplementary analyses](revision_03/guide/Online_Resource_1.md) · [Source credits](#data-sources-and-reuse)

A supplier opens six cups of 50 sheets to assemble four stator cores of 71 sheets each. Which individual refill observations settle a traceability inquiry? The analysis distinguishes excluding additional destinations (P), establishing every proposed transfer (N) and determining all shipped quantities (Q).

[Four additional Isaac Sim runs](revision_05/README.md) extend the case to 16 stacks under each of four timing conditions. A selected set of 15 refill observations ruled out 163 of 201 candidate pairs without missing any of the 38 exposed pairs. Table 6 compares the serialized trace payload and in-memory lookup time with alternative record formats. Run `python -B revision_05/reproduce.py --output ../new-results` for this study alone, using the same environment as below.

![Records needed for each 120-second arrival alignment and offsets resolved under two selection policies](figures/arrival.png)

For the simulated run, two records suffice if the alignment is known at selection. A single set specified before alignment is known requires four records to cover the 120 integer offsets. These are alternative views of one run. Identifier loss on two physical lines is evaluated separately. Neither archive records verified tray depletion.

## Reproduce the article

Use the v1.3.0 release asset or the matching journal supplement (ESM_1.zip). Extract it to a new folder. Activate a clean Python 3.12 virtual environment. From the folder containing MANIFEST.sha256, run the following commands with assertions enabled.

~~~sh
python -m pip install -r requirements-render.txt
python -B revision_03/reproduce.py --full --output ../article
~~~

The output directory must be new, outside the extracted release. The command creates **21 files** comprising six figure PDFs, six main table CSVs and nine supplementary table CSVs. It runs the analyses in a temporary directory. To inspect intermediate files, add `--keep-work ../local-run` to the command, with a separate new directory. Keep the intermediate tree local.

The full run retrieves the PHME and CiP records from the specified public revisions. It checks each PHME archive against the [source manifest](revision_01/protocols/pcb_inputs.json), reconstructs the panel and board summaries, and verifies 13 regenerated CSV files against [SHA-256 digests](revision_03/phme_checksums.json). CSV digests use UTF-8 with LF line endings and no byte-order mark. A mismatch stops the run. The release contains **no PHME raw archives or derived datasets**. The authors' summary statistics appear in Online Resource 1. The Figure 5 file is generated locally.

The first run needs network access, about 321 MiB for eight PHME archives and additional temporary space. By default the cache is ~/.cache/pilam_phme2022. To start without cached data, set PHME_DATA to a new external directory before running the command. Existing files are checked again. In case of a failed checksum choose a new cache directory.

| Alternative | Coverage |
|---|---|
| `python -B revision_03/reproduce.py --phme --output ../article-pcb` | Regenerate PHME results and all 21 article files using the other deposited results. Requires the same packages and the PHME inputs. |
| `python -B revision_03/reproduce.py` | Offline integrity and consistency checks using the standard library. Skips the PHME source analysis, online CiP replay and new LP solves. |
| `python -B revision_02/replay.py --verify-only` | Check the archive manifest only. |

The full replay recomputes schedule comparisons, transportation bounds, joint timing and capacity results, and all 1,104 policy certificates. Alternate valid LP dual witnesses are checked for feasibility and objective value. The [supplementary script](revision_03/supplement.py) computes the nine table bodies from the analysis files and compares them with the guide. The released anonymized stator events are the starting point for the simulation analysis. The original simulator and controller are outside the release.

### Verify the 21 outputs

Use a fresh virtual environment (`python -m venv .venv`) and activate it before installing the packages. The reference figures use the Windows x64 CPython 3.12.7 wheels, Matplotlib 3.9.2, its embedded FreeType 2.6.1 and DejaVu Sans. An existing Conda build with a different FreeType can place text differently. The numerical stages also work with the direct dependencies in revision_01/requirements.txt.

~~~sh
python -B revision_03/verify_outputs.py ../article
~~~

This optional check compares 15 CSV files after normalizing line endings and six PDF files byte for byte with the reference digests in revision_03/article.sha256. Other operating systems or font libraries may produce different PDF bytes even when the data agree.

## Locate a result

| Article item | Data, outputs and checks |
|---|---|
| Fig. 1 and Table 1 | [Procedure](figures/Fig1.pdf), [reference allocation](tables/Table1.csv), [anonymous records](revision_02/method/) |
| Fig. 2 and Table 2 | [Quantity intervals](figures/Fig2.pdf), [selected subsets](tables/Table2.csv), [one lot or all lots](revision_03/evidence/lot_minima.csv) |
| Fig. 3 and Table 3 | [Clock alignment](figures/Fig3.pdf), [integer grid](tables/Table3.csv), [continuous offsets](revision_03/evidence/phase_summary.csv), [tied choices](revision_03/evidence/fixed_choices.csv) |
| Fig. 4 and Table 4 | [Capacity](figures/Fig4.pdf), [order records](tables/Table4.csv), [joint design](revision_03/joint/design.md), [joint results](revision_03/joint/joint_summary.csv) |
| Table 5 | [Schedule comparison](tables/Table5.csv), [additional schedules](revision_01/validation/stress.csv), [optimality certificates](revision_03/evidence/policy_certificates.csv) |
| Fig. 6 and Table 6 | [Recorded events and methods](revision_05/README.md), [alerts](revision_05/results/scope.csv), [clock sensitivity](revision_05/results/clock_summary.csv), [timing](revision_05/results/latency_summary.csv) |
| Fig. 5 | [Figure generator](revision_03/artwork/figures.py), [masking protocol](revision_02/fields/methods.md), [both single-query means](revision_03/evidence/cylinder_comparison.csv) |
| Additional analyses | [Hinges](runs/hinge_summary.csv), [board budget calculation](revision_01/code/board_budget.py), [material change windows](revision_01/ocel/change_results.csv), [integer checks](revision_03/evidence/README.md) |

[Figures 1 to 4](figures/) are included. Rebuild all six with the command above. [Figures 1–5](revision_03/artwork/figures.py) and [Fig. 6](revision_05/figure6.py) have separate generators. The monochrome panels use explicit values, line patterns, markers and hatching. Scripts in earlier directories preserve the original analysis sequence. Their old figure numbers do not apply to this version. Table 3 expands the shared 60-second row into six rows. A code such as 2356 means the observations immediately before B02, B03, B05 and B06.

The [offline viewer](revision_02/demo/stator.html) provides the original separate clock and capacity experiments. Download the archive and open the HTML file locally. For the new joint experiment see [the joint results](revision_03/joint/joint_summary.csv). Both sweeps reuse the same four simulated cores. The 49,920 joint settings include the nonbinding time conditions.

## Funding

This work was supported in part by the Institute of Information and Communications Technology Planning and Evaluation (IITP)—Innovative Human Resource Development for Local Intellectualization Program grant funded by Korean Government Ministry of Science and ICT (MSIT) under Grant (IITP-2026-RS-2024-00436773).

## Data sources and reuse

The stator files contain reduced counts and anonymized simulation times. The original line design and controller files remain local. Source identifiers used for scoring are withheld from the observer in the reconstruction. We provide retrieval scripts for both physical datasets. The local replay keeps source data outside the extracted archive.

- Heinisch M, Graves N, van der Aalst WMP (2024), [sOCEL 2.0 hinge production, version 1](https://doi.org/10.5281/zenodo.13638681). The original socel2_hinge.zip is supplied unchanged as review/hinge.zip, MD5 fe837d638e0e0788be67f076de1c3b2d. The archive and adapted hinge tables are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Giordano D, Trevisan M (2022), [PHME Data Challenge](https://github.com/PHME-Datachallenge/Data-Challenge-2022/tree/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec), European Conference of the Prognostics and Health Management Society. The source dataset is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The scripts group alerts by retained fields, mask identifiers and count candidate boards. Use the material in accordance with its attribution, noncommercial and share-alike terms. Source files remain with their providers. Archived releases before v1.2.1 used a different distribution model. Use v1.3.0 to reproduce this article.
- Jourdan and colleagues, [CiP acquisition repository](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d). Only derived summaries and retrieval code are supplied. The original CSV and workbook files remain at source. Consult the repository for applicable terms.

These source-specific licenses apply to the identified materials. No additional permission to redistribute the original engineering files or cylinder source records is implied.
