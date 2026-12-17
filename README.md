# ValiNarr

Code, research questions and answers for the paper "ValiNarr: Hybrid, Expert-Guided Extraction of Policy
Narratives into Validated Knowledge Graphs".

ValiNarr extracts policy narratives from news articles with an open language model, stores them in an RDF graph
based on the Narrative Policy Framework (NPF), validates the graph with SHACL, and answers research questions with
SPARQL queries that the model writes.

![The ValiNarr pipeline](docs/pipeline.png)

## Where to look

| what | where |
|---|---|
| The 25 research questions, from the domain expert | [config/research_questions.md](config/research_questions.md) |
| Queries, answers and LLM judgement of the query for every question | [results/ANSWERS.md](results/ANSWERS.md) |
| Full result tables of the queries | [results/tables/](results/tables) |
| Answers of the LLM-only baseline | [results/baseline_answers.md](results/baseline_answers.md) |
| Numbers of the evaluation | [results/evaluation/](results/evaluation) |
| Prompts, schemas, SHACL shapes, field definitions | [config/](config) |

The answers are model output. An LLM judged the queries; no domain expert has checked the answers.

The corpus (600 news articles on China's energy transition, 300 Chinese and 300 English) and the human annotations
are not included. The extraction records and graphs are left out too, because they contain article titles and
article-level content.

## Pipeline

| step | what it does | code | configuration |
|---|---|---|---|
| `stage1` | extracts the shared NPF core once per article: setting, characters, speakers, plot, moral | `pipeline/extract.py` | `stage1_prompt.md`, `stage1_schema.json` |
| `stage2` | for each research question, extracts only the fields that question needs, linked to the stage 1 characters and speakers | `pipeline/extract.py` | `stage2_prompt.md`, `stage2_schema.json`, `rq_fields.json` |
| `kg` | converts the records to RDF, with one graph per question, and adds a confidence score to each stage 2 item: the share of the repeated extractions that contain it | `pipeline/to_rdf.py`, `pipeline/confidence.py` | |
| `shacl` | validates the NPF core before and after the repairs in code | `pipeline/validate.py` | `shapes.ttl` |
| `patterns` | for three comparative questions, compares the narratives of the outlet groups with a Weisfeiler-Lehman graph kernel and a two-sample test; it also clusters the narratives | `pipeline/patterns.py` | `patterns.json` |
| `sparql` | the model writes a query from the vocabulary of the question's graph, the query runs, and the model summarises the rows | `pipeline/sparql.py` | `vocabulary.md`, `sparql_prompt.md`, `answer_prompt.md` |

Only `stage1`, `stage2` and `sparql` call the language model.

## Running it

1. Install the packages (Python 3.10 or later):

   ```
   pip install -r requirements.txt
   ```

2. Start an OpenAI-compatible server that supports JSON-schema output. The paper used Gemma 4 31B
   (`google/gemma-4-31B-it`, 4-bit) with vLLM:

   ```
   vllm serve <model path> --served-model-name gemma4-31b --max-model-len 24576
   ```

3. Set `LLM_URL` (default `http://127.0.0.1:8000/v1/chat/completions`) and `LLM_MODEL` (default `gemma4-31b`).

4. Put your articles in `data/articles.jsonl` (format in [data/README.md](data/README.md)) and run:

   ```
   python run.py                                    # everything
   python run.py --limit 20                         # a first try
   python run.py --steps kg,shacl                   # some steps, on existing extractions
   python run.py --steps stage2,kg,sparql --questions CS1,GV4
   ```

All calls use temperature 0 and a fixed seed, and responses are cached in `cache/`.

To use another topic, change the research questions, the stage 2 fields and the question-to-field mapping in
`config/`. The RDF conversion and the query vocabulary follow the stage 2 schema, so new fields need no new code.
The confidence score compares items by the labels set in `pipeline/confidence.py`; add a line there for a new field.

## Experiments

| experiment | command | result file |
|---|---|---|
| Shared core, evidence links, counts across questions | `python eval/graph_checks.py` | `graph_checks.json` |
| Agreement with human coders | `python eval/human_agreement.py --annotations <file>` | `human_agreement.json` |
| SHACL validation | `python run.py --steps shacl` | `shacl_report.json` |
| Stability of a field across questions | `python eval/field_consistency.py` | `field_consistency.json` |
| Items retained by a majority filter on the confidence scores | `python eval/confidence_eval.py` | `confidence.json` |
| Narrative comparison between outlet groups | `python run.py --steps patterns` | `narrative_comparison_<qid>.json` |
| LLM-only baseline, notes in original and reversed order | `python eval/baseline_llm_only.py`, then `python eval/baseline_compare.py` | `baseline_compare.json` |

An LLM judged how well each query addresses its question; its verdicts are in `eval/query_judgement.json`.
`python eval/export_results.py` collects the results of a run in `results/`.

## SHACL rules

| rule | meaning | severity |
|---|---|---|
| R1 | a narrative has at most one plot | violation |
| R2 | a character has exactly one role: Hero, Villain, Victim, Beneficiary, Unclear or None | violation |
| R3 | a character has exactly one level: State-level, Domain-level, Citizen-level or Abstract force | violation |
| R4 | the plot type is one of eight NPF plot types, or none | violation |
| R5 | a character acts or is affected in at least one plot step | warning |
| R6 | characters and speakers have a name, plot steps have an event | violation |
| R7 | moral type and speaker stance come from the permitted lists | violation |
| R8 | actors, targets and linked speakers refer to characters of the same narrative | violation |
| R9 | the actor of a plot step is not also its target | violation |

R1 to R5 were specified by the domain expert. R6 to R9 are general checks.
