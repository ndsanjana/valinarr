# Data

The corpus of the paper is not included. To run the pipeline on your own texts, create `articles.jsonl` here with
one JSON object per line:

| key | value |
|---|---|
| `id` | unique id of the form `XX-LANG-number`, for example `ET-EN-01`; no underscores |
| `lang` | language code, for example `EN` |
| `outlet` | name of the outlet |
| `group` | type of outlet, used for group comparisons |
| `date` | publication date, `YYYY-MM-DD` |
| `year` | publication year |
| `title` | title |
| `url` | address, used to match the human annotations |
| `sentences` | list of sentences; the first 160 are used |

Files in this folder other than this one are ignored by git.
