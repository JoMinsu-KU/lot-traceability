# Which empty-tray records suffice to trace lots in serial assembly with unequal batch sizes?

Research data, Python scripts and numerical results for the manuscript by **Minsu Jo, Namhyun Yoo, Beomseok Kim and Jinhong Yang**. Minsu Jo and Namhyun Yoo share first authorship.

[Download v1.0.0](https://github.com/JoMinsu-KU/lot-traceability/releases/download/v1.0.0/lot-traceability-v1.0.0.zip) · [Reproduction guide](revision_02/REPRODUCE.md) · [Supplementary analyses](revision_02/guide/Online_Resource_1.md) · [Data sources and reuse](#data-sources-and-reuse)

A tray receives six cups of 50 sheets. Four stator cores consume 71 sheets each. A recipient knows how many sheets were issued and which cups opened during each order. Which empty-tray observations allow the recipient to exclude extra destinations, prove reported transfers or recover every quantity?

## Try the stator example

Download and extract the archive and open [stator.html](revision_02/demo/stator.html) in a browser. The English and Korean viewer works offline. Select the arrival clock, a 120-second bin and a 19-second offset. Observations before B03 and B05 resolve the quantities for that export. To cover every tested offset with one fixed selection, retain the observations before B02, B03, B05 and B06.

![Clock offsets requiring each observation and coverage obtained with fixed or after-export choices](figures/arrival.png)

These 120 alignments are alternative views of **one simulation**. The two physical datasets below test identifier loss. Neither records verified depletion of the tray.

## Reproduce the analysis

Run these commands at the repository root with Python 3.12. The first two checks use the standard library only.

~~~sh
python -B revision_02/replay.py
python -B tables/build.py --check
~~~

The offline run checks file hashes, 32,384 observation combinations, 68,190 distinct cell intervals, 3,036 goal-specific minima and 18 common minima. The public manufacturing checks in this mode use the stored summaries. The [complete replay](revision_02/REPRODUCE.md) also processes the original public datasets and solves the transportation programs. It needs a network connection, about 321 MiB for the PCB cache and additional temporary space. The reference run used Windows and Python 3.12.7.

~~~sh
python -m pip install -r revision_01/requirements.txt
python -B revision_02/replay.py --full
~~~

## Locate a result

| Manuscript result | Table or data | How to check it |
|---|---|---|
| Stator reference | [Table 1](tables/Table1.csv) · [ledger](data/stator_reduced.json) | [Six admissions, 284 picks and 16 remaining pieces](revision_02/method/) |
| Alternative sets of observations | [Table 2](tables/Table2.csv) · [all cases](revision_02/cross/cases.csv) | [Interpretation and keys](revision_02/cross/goals.md) |
| Clock resolution and one fixed choice | [Table 3](tables/Table3.csv) · [coverage](revision_02/cross/fixed.csv) | [Interval rules](revision_02/method/criteria.py) |
| Assumed tray capacity | [Table 4](tables/Table4.csv) · [52 settings](revision_02/cross/capacity_summary.csv) | [Flow check](revision_02/audit/verify_flow.py) · [event enumeration](revision_02/audit/verify_capacity.py) |
| Budget comparison | [Table 5](tables/Table5.csv) · [480 additional schedules](revision_01/validation/schedules.json) | [Paired results](revision_01/validation/stress.csv) |
| Other data | [Hinges](runs/hinge_summary.csv) · [PCB](revision_02/fields/aoi_bounds.csv) · [cylinders](revision_02/fields/cylinder_bounds.csv) | [Masking rules and controls](revision_02/fields/methods.md) |

The current table numbers are in [tables](tables/). Table 3 expands the shared 60-second row by marker and goal. Values are supplied before rounding. Earlier calculations remain in the root and revision_01 directories. The revision_02 directory contains the extended criteria, crossed tests and audits. References to a review in study protocols describe an internal mock review.

- **P** excludes links absent from the reference. **N** requires all reference links to be present. **Q** fixes shipped cell quantities.
- A selection such as 235 means before cups B02, B03 and B05. In earlier schedule output the same boundaries are numbered after cups 1, 2 and 4.
- The clock tests and capacity tests use separate designs. The final inventory column does not enter the shipped width or the candidate count.

## Data sources and reuse

The stator files contain reduced counts and anonymized simulation times. The original line design and controller files remain local. Source identifiers used for scoring are withheld from the observer in the reconstruction. We supply retrieval scripts and aggregate results for the two physical manufacturing datasets.

- Heinisch M, Graves N, van der Aalst WMP (2024), [sOCEL 2.0 hinge production, version 1](https://doi.org/10.5281/zenodo.13638681). The original socel2_hinge.zip is supplied unchanged as review/hinge.zip, MD5 fe837d638e0e0788be67f076de1c3b2d. The archive and adapted hinge tables are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Giordano D, Trevisan M (2022), [PHME Data Challenge](https://github.com/PHME-Datachallenge/Data-Challenge-2022/tree/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec), European Conference of the Prognostics and Health Management Society. The PHME material and adaptations use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes include field projection, masking, counting and combining alerts. The original archives remain at source.
- Jourdan and colleagues, [CiP acquisition repository](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d). Only derived summaries and retrieval code are supplied. The original CSV and workbook files remain at source. Consult the repository for applicable terms.

These source-specific licenses apply to the identified materials. No additional permission to redistribute the original engineering files or cylinder source records is implied.
