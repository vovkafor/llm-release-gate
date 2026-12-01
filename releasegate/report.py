"""A portable HTML evidence report and a compact GitHub job summary."""

from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import quote

SOURCE = "https://github.com/vovkafor/ops-rag/blob/34c7715641dbfd4867482853393085bd877592f5/data/runbooks"
LABELS = {
    "prompt-regression": ("Prompt regression", "The answer changes a concurrency limit while the citation still matches the source."),
    "retrieval-regression": ("Retrieval regression", "Search uses the first runbook revision after a newer one takes effect."),
    "citation-regression": ("Citation regression", "The formatter adds punctuation that never appeared in the source."),
    "fixed": ("Corrected candidate", "Recheck the reader contract, retrieval scores and answer quality after a prompt correction."),
}
CSS = """
:root{color-scheme:light;--bg:#f7f7f2;--paper:#fff;--ink:#1c211e;--muted:#545c56;--line:#dce1d7;
--green:#16543e;--red:#922c24;--amber:#694b09;font:16px/1.55 system-ui,-apple-system,BlinkMacSystemFont,sans-serif;
color:var(--ink);background:var(--bg)}
*{box-sizing:border-box}body{margin:0}.wrap{max-width:1100px;margin:auto;padding:0 clamp(20px,5vw,60px)}
header{border-bottom:1px solid var(--line)}.top{min-height:64px;display:flex;align-items:center;justify-content:space-between;gap:15px}
.brand{display:inline-flex;gap:9px;align-items:center;font-weight:760}.logo{background:var(--ink);color:white;width:23px;height:23px;
display:grid;place-items:center;border-radius:5px;font:700 12px system-ui}header nav{display:flex;gap:14px;font-size:.84rem}
a{color:var(--green);text-underline-offset:3px}a:hover{text-decoration-thickness:2px}
a:focus-visible,summary:focus-visible{outline:2px solid var(--green);outline-offset:3px}
main{padding-top:clamp(30px,6vw,64px)!important;padding-bottom:54px!important}
h1,h2,h3,p{margin:0}h1{font-size:clamp(2.35rem,6.8vw,4.5rem);letter-spacing:-.048em;line-height:1.04;font-weight:760}
h2{font-size:1.32rem;letter-spacing:-.034em}h3{font-size:1rem}.lead{margin-top:15px;max-width:66ch;color:var(--muted);font-size:1.06rem}
.kicker{font:650 .73rem/1.3 ui-monospace,monospace;text-transform:uppercase;letter-spacing:.11em;color:var(--muted);margin-bottom:12px}
.hero{display:flex;justify-content:space-between;align-items:flex-start;gap:15px}.hero .tag{margin-top:5px}
.tag{border-radius:99px;padding:.34rem .58rem;font:700 .71rem/1.15 ui-monospace,monospace;white-space:nowrap;display:inline-block}
.pass{color:var(--green);background:#e6f3e9}.blocked{color:var(--red);background:#fbece7}.review{color:var(--amber);background:#fbf1d9}
section{margin-top:26px}.panel{border:1px solid var(--line);border-radius:11px;background:var(--paper);overflow:hidden}.box{padding:20px}
.sec{margin-bottom:11px}.note,small{color:var(--muted);font-size:.86rem}.note{margin-top:4px}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}.metric{padding:16px 18px}.metric+.metric{border-left:1px solid var(--line)}
.metric span{display:block;font-size:.79rem;color:var(--muted)}.metric strong{display:block;font-size:1.15rem;font-variant-numeric:tabular-nums}
.item{padding:15px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px}.item+.item,details+details{border-top:1px solid var(--line)}
a.item{text-decoration:none;color:var(--ink)}a.item:hover,summary:hover{background:#f4f9f3}a.item h3{color:var(--green)}
summary{cursor:pointer;font-weight:650;padding:12px 19px}summary .tag{float:right;margin-top:2px}summary small{margin-left:5px;font-weight:400}
.inside{padding:0 19px 19px}.split{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:11px}
.cell{padding:12px;background:var(--bg);border-radius:7px;overflow-wrap:anywhere}.cell p+p,.cell h3+p{margin-top:6px}
.source{margin-top:8px;font-size:.86rem;overflow-wrap:anywhere}.code{font-family:ui-monospace,monospace;font-size:.82em}
ul{padding-left:19px;margin:4px 0 0}li+li{margin-top:4px}footer{color:var(--muted);border-top:1px solid var(--line);font-size:.8rem;padding:17px 0 26px}
@media(max-width:640px){.hero{flex-direction:column;gap:8px}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}
.metric:nth-child(3){border-left:0}.metric:nth-child(n+3){border-top:1px solid var(--line)}.split{grid-template-columns:1fr}
.item{padding:13px;gap:8px}summary{padding:11px 13px}.inside{padding:0 13px 13px}summary small{display:none}}
"""


def e(value: object) -> str:
    return escape(str(value), quote=True)


def tag(text: str) -> str:
    style = {"PASS": "pass", "BLOCKED": "blocked"}.get(text, "review")
    return f'<span class="tag {style}">{e(text)}</span>'


def page(title: str, body: str, nav: str, footer: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · LLM Release Gate</title><style>{CSS}</style></head>
<body><header><div class="wrap top"><div class="brand"><span class="logo" aria-hidden="true">✓</span>LLM Release Gate</div>
<nav aria-label="Report links">{nav}</nav></div></header><main class="wrap">{body}</main>
<footer><div class="wrap">{footer}</div></footer></body></html>
"""


def metric_grid(metrics: list[tuple[str, object]]) -> str:
    cells = "".join(f'<div class="metric"><span>{e(key)}</span><strong>{e(value)}</strong></div>'
                    for key, value in metrics)
    return f'<section class="panel metrics" aria-label="Metrics">{cells}</section>'


def source_link(item: dict[str, Any]) -> str:
    filename = quote(item["file"], safe="")
    return f'<a class="code" href="{SOURCE}/{filename}?plain=1#L{int(item["start"])}-L{int(item["end"])}">{e(item["id"])}</a>'


def side(row: dict[str, Any], name: str) -> str:
    answer, judge = row["answer"], row["judge"]
    text = e(answer["answer"]) if answer else "Invalid reader response. Inspect the JSON report."
    document = next((p for p in row["retrieved"] if answer and p["id"] == answer["source"]), None)
    citation = ""
    if answer and answer["source"]:
        link = source_link(document) if document else e(answer["source"])
        citation = f'<p class="source">{link}</p><p class="note">“{e(answer["quote"])}”</p>'
    ranking = "".join(f"<li>{source_link(p)}</li>" for p in row["retrieved"]) or "<li>No results</li>"
    ballots = ""
    if judge:
        for ballot in judge["ballots"]:
            evidence = f'“{e(ballot["answer_quote"])}”' if ballot["answer_quote"] else ""
            if ballot["reference_quote"]:
                evidence += f' ↔ “{e(ballot["reference_quote"])}”'
            ballots += f'<li><strong>{e(ballot["verdict"])}</strong> · {e(ballot["reason"])} <small>{evidence}</small></li>'
        ballots = f'<p class="note">Judge consensus · {e(judge["verdict"])}</p><ul>{ballots}</ul>'
    return (f'<div class="cell"><h3>{e(name)}</h3><p>{text}</p>{citation}'
            f'<p class="note">Ranked evidence</p><ul>{ranking}</ul>{ballots}</div>')


def render(report: dict[str, Any]) -> str:
    base, candidate = report["baseline"], report["candidate"]
    old, new, cal = base["metrics"], candidate["metrics"], report["calibration"]
    name, count, k = candidate["name"], len(candidate["cases"]), report["k"]
    title, description = LABELS.get(name, (name, f'Comparison against {base["name"]}.'))
    metrics = metric_grid([
        (f"Recall@{k}", f"{old['recall']:.0%} → {new['recall']:.0%}"),
        (f"MRR@{k}", f"{old['mrr']:.3f} → {new['mrr']:.3f}"),
        ("Reader contract", f"{old['passed_contract']} → {new['passed_contract']} / {count}"),
        ("Judge calibration", f"{cal['correct']} / {cal['count']}"),
    ])
    findings = ""
    by_case: dict[str, str] = {}
    for key, badge in (("blockers", "BLOCKED"), ("review", "REVIEW")):
        for item in report[key]:
            heading = e(item["code"].replace("_", " ").capitalize())
            case = item["case"]
            if case:
                by_case.setdefault(case, badge)
                heading = f'<a href="#case-{e(case)}">{heading}</a>'
            findings += f'<div class="item"><div><h3>{heading}</h3><p class="note">{e(item["detail"])}</p></div>{tag(badge)}</div>'
    findings = findings or '<div class="box">No blocking regressions or findings requiring review.</div>'
    rows = ""
    for key in sorted(candidate["cases"], key=lambda key: key not in by_case):
        row = candidate["cases"][key]
        references = " · ".join(source_link(item) for item in row["expected"]) or "Abstention expected"
        opened = " open" if len(by_case) == 1 and key in by_case else ""
        rows += (f'<details id="case-{e(key)}"{opened}><summary>{e(key.replace("-", " ").capitalize())} '
                 f'<small>{e(row["as_of"])}</small>{tag(by_case.get(key, "PASS"))}</summary><div class="inside">'
                 f'<p>{e(row["question"])}</p><p class="source">Expected · {references}</p><div class="split">'
                 f'{side(base["cases"][key], "Baseline")}{side(row, title)}</div></div></details>')
    phase = "Recorded model time" if report["mode"] == "replay" else "Model time"
    fee = format(new["provider_fee_usd"], ".2f")
    footer = (f'{e(phase)} {(new["reader_ms"] + new["judge_ms"]) / 1000:.2f} s · '
              f'{new["input_tokens"]:,} input / {new["output_tokens"]:,} output tokens · USD {fee} provider fee')
    body = f"""
<div class="hero"><div><div class="kicker">Ops RAG / {e(report['mode'])}</div><h1>{e(title)}</h1></div>{tag(report["status"])}</div>
<p class="lead">{e(description)}</p>{metrics}
<section><h2 class="sec">Release decision</h2><div class="panel">{findings}</div></section>
<section><div class="sec"><h2>Case evidence</h2><p class="note">Open a case to compare answers, runbook revisions and judge ballots.</p></div>
<div class="panel">{rows}</div></section>
<section class="panel box"><h2>Judge qualification</h2><p class="note">{"Qualified to block" if cal["qualified"] else "Advisory only"} ·
{cal["fail_precision"]:.0%} fail precision · {cal["fail_recall"]:.0%} fail recall · {cal["false_blocks"]} false blocks on the labeled holdout.</p></section>
"""
    nav = '<a href="../index.html">Scenarios</a>' if report.get("demo") else ""
    return page(title, body, nav + '<a href="report.json">JSON</a>', footer)


def demo_index(reports: list[dict[str, Any]]) -> str:
    items = ""
    for report in reports:
        name = report["candidate"]["name"]
        title, description = LABELS[name]
        items += (f'<a class="item" href="{quote(name, safe="")}/index.html"><div><h3>{e(title)} '
                  f'<span aria-hidden="true">↗</span></h3><p class="note">{e(description)}</p></div>{tag(report["status"])}</a>')
    cal = reports[0]["calibration"]
    metrics = metric_grid([
        ("Scenarios", len(reports)), ("Blocked candidates", sum(r["status"] == "BLOCKED" for r in reports)),
        ("Release cases", len(reports[0]["baseline"]["cases"])), ("Judge agreement", f"{cal['correct']} / {cal['count']}"),
    ])
    body = f"""
<div class="kicker">Ops RAG / release review</div><h1>Release decisions<br>with evidence.</h1>
<p class="lead">Compare one baseline with four candidate builds. Inspect what changed, what the gate caught and the exact runbook text behind each decision.</p>
{metrics}<section><h2 class="sec">Candidate builds</h2><div class="panel">{items}</div></section>"""
    return page("Demo", body, "", "Synthetic runbooks and labels · Open a candidate to inspect its JSON evidence.")


def summary(report: dict[str, Any]) -> str:
    base, candidate = report["baseline"], report["candidate"]
    left, right, cal = base["metrics"], candidate["metrics"], report["calibration"]
    lines = [
        f'## {report["status"]} · {e(candidate["name"])} vs {e(base["name"])}',
        "", "| Check | Baseline | Candidate |", "| --- | ---: | ---: |",
        f'| Recall@{report["k"]} | {left["recall"]:.1%} | {right["recall"]:.1%} |',
        f'| MRR@{report["k"]} | {left["mrr"]:.3f} | {right["mrr"]:.3f} |',
        f'| Reader contract | {left["passed_contract"]} | {right["passed_contract"]} |', "",
        f'Judge holdout: {cal["correct"]}/{cal["count"]} agreement, {cal["fail_precision"]:.0%} fail precision, '
        f'{cal["fail_recall"]:.0%} fail recall. Mode: {e(report["mode"])}.', "",
    ]
    for findings, heading in ((report["blockers"], "Blocking findings"), (report["review"], "Needs human review")):
        if findings:
            lines.extend([f"### {heading}", ""])
            for item in findings:
                lines.append(f'- {e(item["case"] or "Suite")} · {e(item["code"])}. {e(item["detail"])}')
            lines.append("")
    return "\n".join(lines) + "\n"
