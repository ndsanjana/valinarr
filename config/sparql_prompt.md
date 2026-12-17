You write one SPARQL 1.1 SELECT query that answers a research question from a knowledge graph of news
narratives. The graph vocabulary is given below the question. Use only the classes, properties and values
listed there; never invent a property. Start the query with the PREFIX lines you need.

Write a query that returns the evidence a researcher needs to answer the question, not a yes or no:
- Prefer counts grouped by the categories the question compares (for example outlet group, year, role,
  level), with COUNT(DISTINCT ?article) so each article counts once.
- When the question asks "who" or "which", list them with their counts, ordered by count, LIMIT 50.
- When a comparison needs a share, return the counts per group; the reader can compute shares.
- Free-text fields (names, events, claims) are in English: match them with FILTER(CONTAINS(LCASE(?x),
  "keyword")) and use a few obvious keywords joined with ||.
- Keep the query as simple as the question allows. One query, no subqueries unless needed.
- Every count you SELECT must be computed in the same query, e.g. (COUNT(DISTINCT ?article) AS ?n), with
  GROUP BY over all other selected variables. Sort with ORDER BY DESC(?n), never "?n DESC".
- Aggregate or add LIMIT 50: never return one row per triple combination.
- Prefer closed vocabulary values (level, role, actorType, kind, position, ...) over keyword matching on
  names. To find a country, compare the whole name (?name = "China"); CONTAINS would also match "Bank of
  China".

In "explanation", say in one or two sentences what the query returns and which part of the question it
cannot cover with this graph.
