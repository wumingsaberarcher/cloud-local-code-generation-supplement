# Cloud–local code generation: data and result checks

Companion to Kangbo Tang and Tiancheng Li, [*Within-Task Cloud and Local Division Reduces Cloud Tokens and Cost in Code Generation* (preprint v1)](https://www.preprints.org/manuscript/202612.3487). The preprint has not been peer reviewed. Use the article URL while DOI `10.20944/preprints202612.3487.v1` is being registered.

## Check the published results

Download [`supplementary-20261230.zip`](https://github.com/wumingsaberarcher/cloud-local-code-generation-supplement/releases/download/v2026.12.30/supplementary-20261230.zip) from the [original S1–S16 release](https://github.com/wumingsaberarcher/cloud-local-code-generation-supplement/releases/tag/v2026.12.30). Put it next to [`verify_results.py`](verify_results.py) and run:

```sh
python verify_results.py supplementary-20261230.zip
```

Requires Python 3.9 or later; no packages, GPU, cloud account, API key, or network access after download. The script reads the ZIP without extracting it and exits nonzero if a check fails.

- **S11 / Table 2:** Checks the ranges reported across seven same-machine comparisons: cloud tokens fell 49.12–72.96%, reported cloud costs fell 35.32–61.39%, and hidden full-pass rates changed by −7.45 to +6.55 percentage points. The usage ranges come from the published summary; the pass-rate differences are recalculated from the reported counts. Cloud cost does not include local compute.
- **S13 / Table 4:** Checks the published three-arm summary for a separate 94-task desktop RTX 5090 run. Cloud-only, mandatory review, and stop-after-local-completion recorded 635, 658, and 410 requests with usage, respectively, and 58, 57, and 54 hidden full passes out of 94. The review arm had one additional timeout without usage. The script also checks the ten-task rewrite audit.
- **S16 / Table 5:** Recomputes paired pass counts, requests, tokens, and estimated costs from the 290 per-task rows. Both arms passed 204 tasks, but each passed 29 that the other did not. The closing-adjusted costs are read from the summary, since the per-task table does not separate those requests. This run used the ClassEval-Pro offline evaluator and is not included in the seven-round ranges or directly comparable with the earlier S14 run.

The archive also contains a Chinese reading guide (`00_阅读说明.md`), benchmark scopes, machine configurations, and usage reconciliation tables. The public data allow **offline result verification**; this repository does not include the full experiment runner, model setup, or hidden-test environment for end-to-end reruns.

## What is the stopping rule?

We use **receipt-gated stopping** as a descriptive name. The cloud model reads the task and hands off a specification once. The local model edits, diagnoses, and runs visible tests. A passing receipt records completed work, no error, and successful diagnostics and visible tests on the final code. If accepted, the workflow ends without a second cloud review; otherwise, the task returns to the cloud. Hidden tests evaluate the delivered code separately and do not determine the stopping decision.

In the main experiments the cloud could read the receipt and close the task. The separate S16 variant moved that final closeout to a local program when the receipt met the acceptance conditions. The S13 comparison isolates whether the cloud is brought back for review; it does not establish that skipping review preserves hidden-test quality in every setting.
