# JuPedSim Verification

Verification tests of [JuPedSim](https://www.jupedsim.org) against the test cases of IMO MSC.1/Circ.1533, RiMEA 4.1.1, NIST TN 1822 and ISO 20414:2020. Each row page gives the definition, the expected result, the deviations of our test from the standard, the scenario, the outcome with the recorded values and the executed notebook. The outcomes come from the run named under {ref}`Provenance <provenance>`, not from a live check. This is verification, not validation: no comparison with experimental data has been run. The notebooks and scenarios ship with JuPedSim in `jupedsim.validation_verification`; run them with `python -m jupedsim.validation_verification`.

> Verification only; no validation comparisons have been run (\#165).

## Tested models

The tests were run with `CollisionFreeSpeedModelTordeux2016`, the model that JuPedSim 1.x called `CollisionFreeSpeedModel`. Only RiMEA Test 4 uses another model, `WarpDriverModel` with its default parameters. **The default model of JuPedSim 2.0, `CollisionFreeSpeedModel`, is a different model and has not been tested, and neither have the other built-in models.** The outcomes do not carry over to them.

- Agents have a radius of 0.15 m. The disabled occupant in NIST Verif.2.10 and ISO Test 7 has a radius of 0.4 m.
- The neighbour repulsion of `CollisionFreeSpeedModelTordeux2016` has strength 2.6 and range 0.1 m. RiMEA Test 12c uses strength 2.5. IMO Tests 7, 11 and 12 and NIST Verif.2.6 use the default strength of the class, 8.0.

The scenario files and the code in the notebooks use the 1.x model names: `CollisionFreeSpeedModel` there stands for `CollisionFreeSpeedModelTordeux2016`. The result blocks show the 2.0 names.

## Outcomes

```{vv-summary}
```

## Legend

```{vv-legend}
```

## References

- International Maritime Organization (2016). Revised guidelines on evacuation analysis for new and existing passenger ships. MSC.1/Circ.1533, 6 June 2016. [https://edocs.imo.org/Final%20Documents/English/MSC.1-CIRC.1533%20(E).docx](https://edocs.imo.org/Final%20Documents/English/MSC.1-CIRC.1533%20(E).docx)
- RiMEA e.V. (2025). RiMEA: Richtlinie für Mikroskopische Entfluchtungsanalysen / Guideline for Microscopic Evacuation Analysis, version 4.1.1. [https://rimea.de/](https://rimea.de/)
- Ronchi, E., Kuligowski, E. D., Reneke, P. A., Peacock, R. D., Nilsson, D. (2013). The Process of Verification and Validation of Building Fire Evacuation Models. NIST Technical Note 1822. National Institute of Standards and Technology. [10.6028/NIST.TN.1822](https://doi.org/10.6028/NIST.TN.1822)
- ISO (2020). ISO 20414:2020, Fire safety engineering - Verification and validation protocol for building fire evacuation models. First edition. International Organization for Standardization, Geneva. [https://www.iso.org/standard/78348.html](https://www.iso.org/standard/78348.html)

(provenance)=
## Provenance

```{vv-provenance}
```

```{toctree}
:hidden:

imo/index
rimea/index
nist/index
iso/index
```
