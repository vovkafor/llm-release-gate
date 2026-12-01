# LLM Release Gate

A GitHub Actions gate for RAG releases. It compares a known baseline with a candidate and leaves an evidence report with the answer, retrieved runbook revision and exact citation behind each decision.

[Open the interactive demo](https://vovkafor.github.io/llm-release-gate/) · [GitHub Actions](https://github.com/vovkafor/llm-release-gate/actions) · [Evaluation protocol](docs/engineering.md)

~~~mermaid
flowchart LR
    A[Baseline + candidate] --> B[Ops RAG search and reader]
    B --> C[Retrieval, schema and citation checks]
    C --> D[Calibrated semantic review]
    C --> E[CI status + evidence]
    D --> E
~~~

[![LLM Release Gate demo showing three blocked builds and one passing build](docs/demo.png)](https://vovkafor.github.io/llm-release-gate/)

## See the gate work

A payment runbook says the connector should use concurrency **four** after an HTTP 429. The prompt regression answers **twelve** and still quotes the runbook correctly. The citation check passes. The semantic review catches the contradiction by comparing the two exact spans.

| Candidate | Recall@3 | Reader contract | Gate |
| --- | ---: | ---: | --- |
| Baseline | 8/8 | 10/10 | Reference |
| Prompt regression | 8/8 | 10/10 | Blocked by semantic review |
| Retrieval regression | 1/8 | 3/10 | Blocked by retrieval and citation relevance |
| Citation regression | 8/8 | 2/10 | Blocked by quote integrity |
| Corrected candidate | 8/8 | 10/10 | Pass |

The judge agreed with 12 of 12 reference labels on a separate set of synthetic examples, with zero false blocks on that set. It can block only after passing qualification and agreeing across three valid ballots on a new regression. Split votes and invalid evidence appear as **Pass with review** if the deterministic gate is green.

## Run it

Python 3.12+. The default evaluation runs search and validators locally and replays responses captured from a local model. It needs no packages, API keys or model download.

~~~sh
python -m releasegate demo --out reports/demo
# Open reports/demo/index.html

python -m releasegate compare --candidate prompt-regression --out reports/prompt
# Exit 1 and save the blocking evidence
~~~

A comparison exits **0** for pass or pass with review, **1** for a blocked candidate, and **2** for an evaluation error. The demo command exits successfully only when each scenario produces its expected result. Reports include HTML, JSON and a GitHub job summary.

~~~sh
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
python -m mypy releasegate vendor tests

docker build -t llm-release-gate .
docker run --rm llm-release-gate compare --candidate fixed
~~~

[Live model setup and capture reproduction](docs/engineering.md) · [Ops RAG source project](https://github.com/vovkafor/ops-rag)
