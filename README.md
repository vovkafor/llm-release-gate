# LLM Release Gate

**English** · [Українська](README.uk.md) · [Русский](README.ru.md)

**Block a model or prompt change when its answer gets worse, even if the citation is valid.**

[**Interactive demo →**](https://vovkafor.github.io/routine-studio/showcase/?project=llm-release-gate&lang=en) · [Video walkthrough](docs/media/walkthrough.webm) · [Run locally](#run-locally)

## Why I built it

I wanted a concrete test for a failure that ordinary assertions miss: an AI can quote the right source and still recommend the wrong action. I built a release gate that shows which checks passed, where an answer changed meaning, and what evidence justified blocking the change.

| **3 blocked** | **1 passed** | **10 cases** |
| --- | --- | --- |
| Regressions detected | Corrected candidate | Synthetic evaluation |

[![Four release candidates with three blocked results and one pass](docs/demo.png)](https://vovkafor.github.io/routine-studio/showcase/?project=llm-release-gate&lang=en)

[Measurement evidence](docs/demo.png)

## Results at a glance

![Reader checks passed](docs/portfolio-evidence.en.svg)

## What to look for

Open the blocked release. After a billing API returns HTTP 429, the candidate recommends a concurrency of **12**. Its own source says **4**. Inspect the parallel answers, quoted runbook, and the judge’s votes.

## How it works

Baseline + candidate → run the same cases → check search and citations → judge meaning → CI verdict with evidence.

~~~mermaid
flowchart LR
    A["Baseline and candidate"] --> B["Run Ops RAG on the same cases"]
    B --> C["Check retrieval, format and citations"]
    C --> E["CI verdict and evidence report"]
    C --> D["Check answer meaning with the qualified judge"]
    D --> E
~~~

## Where it helps

Use the gate before merging a prompt or retrieval change. It reports the specific cases that failed and why.

## What I verified

On **10 synthetic RAG cases**, the demo blocks three deliberately defective candidates and passes the corrected one. Public reports replay recorded model outputs. A separate protocol documents live capture.

[All candidate reports](https://vovkafor.github.io/llm-release-gate/)

## Project walkthrough

[Video walkthrough](docs/media/walkthrough.webm) · [Interactive demo](https://vovkafor.github.io/routine-studio/showcase/?project=llm-release-gate&lang=en)

## Run locally

Python 3.12+. The offline command replays model responses and runs the actual retrieval and validators. Open reports/demo/index.html. For CI, a blocked comparison exits 1, an evaluation error exits 2, and a pass or pass requiring review exits 0. Find the JSON, HTML and job summary in the output folder.

```sh
python3.12 -m releasegate demo --out reports/demo
```

## Reproduce the checks

```sh
python3.12 -m unittest discover -s tests -v
python3.12 -m releasegate compare --candidate prompt-regression --out reports/blocked
```

## How to interpret the results

The judge matches 12/12 separate synthetic labels in the recorded run. A semantic issue blocks release only when qualified votes agree and have valid evidence. Split votes go to review when the deterministic checks pass.

[Technical guide](docs/engineering.md)
