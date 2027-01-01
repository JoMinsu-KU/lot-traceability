# Online Resource 1 · Reproducible analysis of assembly records

**Which empty-tray records suffice to trace lots in serial assembly with unequal batch sizes?**

The International Journal of Advanced Manufacturing Technology

Minsu Jo (1), Namhyun Yoo (2), Beomseok Kim (1) and Jinhong Yang (3). Minsu Jo and Namhyun Yoo contributed equally and share first authorship.

1. Gyeongnam Intelligence Innovation Center, Changwon-si, Gyeongsangnam-do, Republic of Korea
2. Kyungnam University, Changwon-si, Gyeongsangnam-do, Republic of Korea
3. Inje University, Gimhae-si, Gyeongsangnam-do, Republic of Korea

Corresponding author — Jinhong Yang

## Quick offline check

Clone the repository or unpack the release archive and run the command below from the directory containing MANIFEST.sha256. Use Python 3.12 with assertions enabled. Only the Python standard library is needed for this command.

```text
python revision_02/replay.py
```

The script verifies SHA-256 for every distributed file except the manifest itself. All calculations use a disposable copy. To check just the hashes, add `--verify-only`. Open `revision_02/demo/stator.html` locally to explore the original six-cup case. Its controls and data work offline.

The check reconstructs the time ranks from the six admissions and 284 withdrawals, accounts for 16 remaining pieces, enumerates small ledgers and evaluates the reconstruction criteria on all 32,384 stator cases. An independent integer maximum-flow implementation checks 68,190 distinct cell intervals, all tied minimum sets and the policies common to all clock offsets. A separate event-tree test checks the capacity result through seven pieces. The viewer is rebuilt. The physical-data checks in this mode use exported summary tables, including histograms and the operator–repair cross-tabulation.

## Full reproduction with public files

The analysis used Python 3.12.7 on a Windows CPU. Install the pinned dependencies into an isolated Python 3.12 environment. A network connection is needed to retrieve the public manufacturing records.

```text
python -m pip install -r revision_01/requirements.txt
python revision_02/replay.py --full
```

The full option repeats the original simulation analyses, schedule generation, public-record processing, capacity and timing analyses, all transportation programs and the offline checks. It also regenerates the figure inputs and plots. The extracted archive remains unchanged. PHME archives occupy about 321 MiB in the external cache at `~/.cache/pilam_phme2022`. The optional PHME_DATA environment variable sets a different cache directory. The cylinder scripts request data from the pinned repository. No remote compute service is used. If a public host is unavailable, the offline checks remain possible.

## Finding the evidence

The archive preserves relative paths because the calculations use shared data and previously defined experiments. In the following map, folder names beginning with revision_02 contain the current study analyses. The parent folders and revision_01 preserve prior computational stages. Table numbers within revision_01 refer only to its original calculations.

| Location | Contents |
|---|---|
| revision_02/method | De-identified simulation admission and withdrawal times, residual tokens, reconstruction criteria, exhaustive checks and figures |
| revision_02/cross | Observations and scoring reference, earliest ranks, all clock and capacity cases, intervals, tied minimum sets, fixed policies, frequency and numerical verification |
| revision_02/audit | Independent maximum-flow and event-tree checks with verification plans |
| revision_02/fields | Explicit roster and masking protocol, label recovery, public data checks and class coverage |
| revision_02/demo | Offline evidence viewer and generation script |
| data, code, runs, protocols, review | Reduced stator reference, original schedules, simulation input archive and independent checks |
| revision_01/validation, revision_01/review | All 480 generated schedules with seeds, paired outcomes and independent checks |
| revision_01/field, revision_01/batches, revision_01/ocel | Additional PCB roster and field budgets, cylinder masks, production-log boundaries and provenance |
| revision_01/code, revision_01/protocols, revision_01/tables | Supplementary scripts, protocols, input hashes and supporting tables |

See the [supplementary analyses](guide/Online_Resource_1.md). If running individual scripts, work in a separate copy because the scripts write their result tables. Running `python revision_02/demo/build_demo.py --test` optionally tests the viewer's JavaScript using Node.js 18 or newer.

## Interpretation and provenance

In the crossed results P excludes extra candidates, N proves every reference link and Q fixes the shipped quantities. The three outcomes are tested separately. An observation immediately before cup 2 corresponds to cut 1 and bit 0 of the mask. The code 235 refers to records before cups 2, 3 and 5. A dash means no records. A vertical bar separates tied choices. Clock offsets are deterministic design cases. The assumed capacities are sensitivity values. Neither physical archive documents verified tray depletion.

The engineering inputs in this archive are reduced derivatives of a single stator simulation. The original design files and controller archive remain with the authors. Released timestamps permit a fresh timing analysis. The anonymized cup and piece labels are used for scoring. Checksums identify the source files without distributing them. No third-party review attachment is used.

- Heinisch M, Graves N, van der Aalst WMP (2024), [sOCEL 2.0 hinge production, version 1](https://doi.org/10.5281/zenodo.13638681). The original socel2_hinge.zip is supplied unchanged as review/hinge.zip, MD5 fe837d638e0e0788be67f076de1c3b2d. The archive and adapted hinge tables are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Giordano D, Trevisan M (2022), [PHME Data Challenge](https://github.com/PHME-Datachallenge/Data-Challenge-2022/tree/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec), European Conference of the Prognostics and Health Management Society. The PHME material and adaptations use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes include field projection, masking, counting and combining alerts. The original archives remain at source.
- Jourdan and colleagues, [CiP acquisition repository](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d). Only derived summaries and retrieval code are supplied. The original CSV and workbook files remain at source. Consult the repository for applicable terms.

These source-specific licenses apply to the identified materials. No additional permission to redistribute the original engineering files or cylinder source records is implied.
