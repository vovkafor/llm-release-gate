# Evaluation protocol

## Release policy

Ten synthetic Ops RAG questions cover current and historical runbooks, overlapping retrieval results and two questions with no supported answer. Passage IDs contain the effective date. BM25 runs against the exact upstream corpus snapshot. Recall@3 is the fraction of labeled passages present among the top three, averaged over answerable cases. MRR@3 averages the reciprocal rank of the first relevant passage. Unsupported questions count towards the reader contract and are excluded from retrieval averages.

The committed policy allows no retrieval drop in this small suite. The baseline needs full Recall@3 and a clean reader contract before it can be used. The candidate must return the expected answer or abstention status and, when answering, cite a relevant retrieved passage with an exact substring. These checks run before the semantic judge. An exact quotation can support the right fact even when the answer contains a different fact.

## Model review

For each eligible case, the judge sees the question, proposed answer and the labeled reference. Three calls use the same model and rubric with separate seeds at low temperature. The semantic judge runs only when the answer passed the deterministic contract and the question has a reference. The evaluator checks exact evidence spans, validates the response shape and requires unanimity. Only a qualified judge can block a case, and only when the baseline has unanimous pass and the candidate has unanimous fail. A split vote, invalid evidence or a judge that misses qualification is reported for review. The three calls share weights and are correlated.

Qualification uses 12 disjoint, hand-labeled synthetic examples. Six contain answers that contradict the reference, including wrong quantities, units, actions and destinations. Abstention cases are handled by deterministic rules in the release suite. Six are valid, including paraphrases and equivalent units. The fixed minimums are 83% agreement, 90% failure precision, 80% failure recall and six labels per class. Unresolved cases count as missing the expected label. The sample is small, has no independent annotator and does not estimate field performance.

The report includes each ballot, including rejected evidence, and the release suite and judge-holdout fingerprints. The baseline, judge policy, labels and captures are review inputs. In a shared repository protect the workflow and those inputs with code review and require the gate check before merging. Test output and published reports contain synthetic text only.

## Replay and live inference

The capture keys are SHA-256 hashes of canonical requests, including the model ID, system prompt, output schema, retrieved passage texts, seed and temperature. CI runs BM25 and all validators again. A reader capture miss exits with an evaluation error rather than using an older response. Judge capture misses appear as invalid ballots. The regression demo itself requires the expected outcome in each scenario.

The shipped capture was recorded from local structured inference. See its provenance for the weight hash and runtime. Model times in replay are recorded inference request times and are reported separately from the freshly measured search time. Provider fees are zero for the loopback calls. Electricity, hardware and capture overhead are outside that figure.

To evaluate a changed prompt or model, update the candidate entry in the catalog and use a local chat-completions backend that supports JSON schema and reports usage. In LM Studio load the recording's quantization as the identifier used in the catalog and policy, then start a loopback server. Other model identifiers can be used after updating the catalog or policy.

~~~sh
python -m releasegate compare --candidate fixed \
  --endpoint http://127.0.0.1:9175/v1 --out reports/live
~~~

Record a fresh capture for all shipped comparisons with the same weights and backend. The model file must correspond to the model loaded in the server. The recording command stores only the file basename and hash.

~~~sh
python -m releasegate demo --record \
  --endpoint http://127.0.0.1:9175/v1 \
  --model-file /path/to/model.gguf --runtime 'Server and backend versions' \
  --capture reports/fresh-capture.json --out reports/live-demo
~~~

For a new model A/B with different weight files, use the live comparison and record each model's independently verified details in the release review. A demo capture records one weight artifact, matching the shipped one-model prompt comparison. Latency and some ballots can vary on another backend or hardware.

[GitHub Actions workflow reference](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [llama.cpp structured output and server reference](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
