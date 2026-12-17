# LLM-only baseline prompts

## map

You help a media researcher answer a research question about news coverage. Read the article and say what it
contributes to the question, using only what the article says. Answer in at most two sentences and name the relevant
actors, positions or claims. If the article says nothing relevant to the question, answer exactly: not addressed

## batch

You help a media researcher answer a research question about news coverage. You get short notes, one per article,
each saying what that article contributes to the question, with the article's outlet group, language and year.
Summarise what this batch of notes shows for the question in at most eight sentences. Give counts of articles where
you can, and keep differences between outlet groups, languages and years. Use only the notes.

## final

You answer a research question about news coverage from summaries of article notes. Each summary covers one batch of
notes; together they cover every article that addresses the question. Do not use outside knowledge.

- answer: three to five sentences stating what the summaries show, with the key numbers.
- limits: one or two sentences on what this approach cannot show for this question.
