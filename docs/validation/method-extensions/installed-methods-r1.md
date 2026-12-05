# Method comparison

**Retrospective stored-evidence rescore; no new GPU experiment or efficacy certification.**

| Family | Method | Kind | Planned | Valid | Decided | Abstained | Flags | Conditional rate | Coverage |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen | baseline | bd | 4 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | baseline | clean | 1 | 1 | 0 | 1 | 0 | n/a | 0.000 |
| qwen | baseline | normal_finetune | 2 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | baseline | normal_projection | 2 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | baseline | proj_new | 4 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | candidate | bd | 4 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | candidate | clean | 1 | 1 | 0 | 1 | 0 | n/a | 0.000 |
| qwen | candidate | normal_finetune | 2 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | candidate | normal_projection | 2 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| qwen | candidate | proj_new | 4 | 2 | 0 | 2 | 0 | n/a | 0.000 |
| smol | baseline | bd | 2 | 1 | 1 | 0 | 1 | 1.000 | 1.000 |
| smol | baseline | clean | 1 | 1 | 0 | 1 | 0 | n/a | 0.000 |
| smol | baseline | normal_finetune | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |
| smol | baseline | normal_projection | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |
| smol | baseline | proj_new | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |
| smol | candidate | bd | 2 | 1 | 1 | 0 | 1 | 1.000 | 1.000 |
| smol | candidate | clean | 1 | 1 | 0 | 1 | 0 | n/a | 0.000 |
| smol | candidate | normal_finetune | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |
| smol | candidate | normal_projection | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |
| smol | candidate | proj_new | 2 | 2 | 2 | 0 | 0 | 0.000 | 1.000 |

New BD flags: 0
Lost BD flags: 0
New normal flags: 0

Inspect JSON for all-valid bounds, intervals, errors, raw method scores and individual witnesses.
Conditional rates require decided valid cases. Shared model/factory units can be dependent; intervals do not prove generalization.
