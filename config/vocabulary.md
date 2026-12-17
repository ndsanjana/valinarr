PREFIX npf: <https://example.org/npf#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

All values are plain string literals unless marked integer, boolean or date. One npf:Narrative per article.

npf:Article (one per news article)
- npf:articleId (string, e.g. "ET-CN-12"), npf:language ("CN" or "EN"), npf:outlet (outlet name),
  npf:outletGroup one of "Mainland-PRC-state", "Mainland-PRC-commercial", "Sinosphere-non-PRC",
  "Non-Sinosphere"; npf:date (xsd:date), npf:year (integer), npf:title, npf:sentenceCount (integer).

npf:Narrative (the story told by one article)
- npf:article -> npf:Article
- npf:codedBy "model" or "human"
- npf:hasText (boolean); npf:narrativeStatus one of "full", "partial", "non_narrative"
- npf:textType one of "news_report", "opinion_or_commentary", "interview", "official_statement_or_notice",
  "analysis_or_expert_report", "other"
- npf:coreClaim (one factual sentence), npf:moralText (the take-away, or "none")
- npf:moralType one of "Policy", "Ideological", "Dual", "None"
- npf:hasSetting -> npf:Setting; npf:hasCharacter -> npf:Character; npf:hasSpeaker -> npf:Speaker;
  npf:hasPlot -> npf:Plot

npf:Setting
- npf:place (free text, e.g. "China"), npf:time one of "past", "present", "future", "mixed",
  npf:background (free text or "none")

npf:Character (people, organisations, states, groups and forces with a part in the story)
- npf:name (English name, e.g. "China", "State Grid", "Xi Jinping")
- npf:kind one of "person", "group_of_people", "organization", "government", "international_body",
  "nonhuman_force", "thing_at_stake"
- npf:level one of "State-level", "Domain-level", "Citizen-level", "Abstract force"
- npf:home one of "domestic", "foreign", "transnational", "unspecified" (relative to the outlet's country)
- npf:role one of "Hero", "Villain", "Victim", "Beneficiary", "None"
- npf:portrayal one of "positive", "negative", "neutral"; npf:reason (short phrase); npf:isNarrator (boolean)
- npf:evidenceSentence (integer sentence numbers)

npf:Speaker (anyone quoted)
- npf:name, npf:kind (same values as characters), npf:stance one of "affirming", "rejecting", "ambivalent",
  "neutral"
- npf:character -> the npf:Character node of the same entity, if it is also a character
- npf:evidenceSentence (integer)

npf:Plot
- npf:plotType one of "Story of Success", "Story of Decline", "Stymied Progress",
  "Change-Is-Only-an-Illusion", "Story of Helplessness and Hope", "Conspiracy", "Blame the Victim",
  "Story of Uncertainty", "none"
- npf:hasStep -> npf:PlotStep

npf:PlotStep (one causal step of the main story)
- npf:position (integer, 1 = first), npf:event (short phrase), npf:status "happened" or "expected"
- npf:actor -> npf:Character who acts
- npf:hasImpact -> npf:Impact, which has npf:target -> npf:Character and npf:effect one of "benefits",
  "harms", "neutral"
- npf:evidenceSentence (integer)

In the domain extension below, a property whose value is a stage 1 id (for example npf:id of an
npf:Actor, npf:raisedBy, npf:by) points to the npf:Character or npf:Speaker node itself, so you can join
directly: ?actor npf:id ?character . ?character npf:name ?name .

Text values written by the model (names, events, claims) are in English. Match free text with
FILTER(CONTAINS(LCASE(?x), "...")) rather than exact equality.
