# LLM Release Gate

**Catch RAG regressions before release. See the evidence behind every decision.**

LLM Release Gate compares a baseline and a candidate in GitHub Actions. It checks retrieval, response format, abstention and citations, then uses a calibrated judge to flag changes in what the answer actually says.

[Open the live demo](https://vovkafor.github.io/llm-release-gate/) · [Inspect a blocked release](https://vovkafor.github.io/llm-release-gate/prompt-regression/) · [View CI runs](https://github.com/vovkafor/llm-release-gate/actions)

[![Four candidate builds in the LLM Release Gate demo, three blocked and one passed](docs/demo.png)](https://vovkafor.github.io/llm-release-gate/)

## A correct citation can hide a wrong answer

In one demo, the candidate tells an operator to set billing concurrency to **twelve** after HTTP 429. Its verbatim citation says to set it to **four**. Search and citation checks pass. The semantic judge blocks the change after all three valid votes identify the contradiction. The report shows both answers, the exact runbook revision and each vote. [Read the runbook](fixtures/runbooks/payments--2026-06-01.md?plain=1#L6) · [Inspect the evidence](https://vovkafor.github.io/llm-release-gate/prompt-regression/)

~~~mermaid
flowchart LR
    A["Baseline and candidate"] --> B["Run Ops RAG on the same cases"]
    B --> C["Check retrieval, format and citations"]
    C --> E["CI verdict and evidence report"]
    C --> D["Check answer meaning with the qualified judge"]
    D --> E
~~~

## What the gate caught

Ten synthetic Ops RAG cases cover historical runbook versions, answers with citations and unsupported questions. Recall@3 here counts how many of the eight answerable questions retrieved the labeled passage in the top three.

| Candidate | Recall@3 | Reader checks | Release decision |
| --- | ---: | ---: | --- |
| Baseline | 8/8 | 10/10 | Reference |
| [Prompt regression](https://vovkafor.github.io/llm-release-gate/prompt-regression/) | 8/8 | 10/10 | Blocked · wrong answer |
| [Retrieval regression](https://vovkafor.github.io/llm-release-gate/retrieval-regression/) | 1/8 | 3/10 | Blocked · outdated runbook |
| [Citation regression](https://vovkafor.github.io/llm-release-gate/citation-regression/) | 8/8 | 2/10 | Blocked · altered quote |
| [Corrected candidate](https://vovkafor.github.io/llm-release-gate/fixed/) | **8/8** | **10/10** | **Pass** |

The judge matched **12/12** reference labels on a separate synthetic set, with zero false blocks on that set. A semantic regression blocks only when the qualified judge unanimously passes the baseline and fails the candidate, with each vote backed by valid evidence. Split votes and invalid evidence go to review when the deterministic checks pass. [Evaluation protocol](docs/engineering.md)

## Run locally

Use Python 3.12 or later. The demo runs retrieval and validators locally. It replays recorded model responses and needs no API key, package install or model download.

~~~sh
git clone https://github.com/vovkafor/llm-release-gate.git
cd llm-release-gate
python -m releasegate demo --out reports/demo
~~~

Open **reports/demo/index.html** in a browser. To reproduce a failing gate, run the command below. It writes HTML, JSON and a GitHub job summary and exits with status **1**.

~~~sh
python -m releasegate compare --candidate prompt-regression --out reports/blocked
~~~

For a single comparison, exit **0** means pass or pass with review, and **2** means an evaluation error. From GitHub Actions, choose **Run workflow** and select a candidate to see the corresponding CI result and downloadable evidence.

## Verification

~~~sh
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
python -m mypy releasegate vendor tests
~~~

~~~sh
docker build -t llm-release-gate .
docker run --rm llm-release-gate compare --candidate fixed
~~~

[Live inference and model capture](docs/engineering.md) · [Ops RAG source project](https://github.com/vovkafor/ops-rag)
