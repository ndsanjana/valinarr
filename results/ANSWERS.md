# Research questions and answers

For every question, the model wrote a SPARQL query, the query ran on that question's graph, and the model summarised up to 60 rows of the result. An LLM judged how well each query addresses its question. The answers are model output: read them together with the query, the limits and the judgement.

The PREFIX lines are left out. All queries use `PREFIX npf: <https://example.org/npf#>`.

## CS1 How do different outlet types frame the trade-off between energy security and decarbonisation?

Fields: formulations, priority, problems

**LLM judgement of the query:** addresses the question in part. Priority position per outlet group as raw counts; groups differ in size (347 vs 21) and language is not split, which hides the one real difference.

```sparql
SELECT ?outletGroup ?priority (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?article a npf:Article ;
           npf:outletGroup ?outletGroup .
  ?narrative npf:article ?article ;
              npf:hasPriority ?priorityNode .
  ?priorityNode npf:position ?priority .
}
GROUP BY ?outletGroup ?priority
ORDER BY DESC(?n)
```

Result: 13 rows ([table](tables/CS1.csv))

**Answer:** Across all outlet types, the most common framing is that the trade-off is 'not_raised', with Mainland-PRC-state (255 articles), Mainland-PRC-commercial (81), and Sinosphere-non-PRC (75) showing the highest counts. Framing the two as 'both_compatible' is the second most frequent approach, led by Mainland-PRC-state (83) and Sinosphere-non-PRC (24). Framing 'security_first' appears in small numbers across Mainland-PRC-state (8), Non-Sinosphere (7), and Sinosphere-non-PRC (4), while 'climate_first' is only recorded once in Mainland-PRC-state outlets.

**Limits:** The query only counts the frequency of priority labels and does not provide the qualitative text or specific arguments used to frame these trade-offs.

## CS2 Who gets a voice (officials, SOEs, experts, foreign bodies), and are citizens ever agents rather than only beneficiaries?

Fields: actors

**LLM judgement of the query:** addresses the question in part. Roles of character actors by type; who gets a voice (quoted speakers) is not tested, and citizen agency is read from the Hero role only.

```sparql
SELECT ?actorType ?role (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasActor ?actor .
  ?actor npf:actorType ?actorType .
  ?actor npf:id ?character .
  ?character npf:role ?role .
  ?narrative npf:article ?article .
}
GROUP BY ?actorType ?role
ORDER BY DESC(?n)
LIMIT 50
```

Result: 45 rows ([table](tables/CS2.csv))

**Answer:** Voices are predominantly represented by central leadership (267 articles), state firms (148), private firms (109), and foreign or international bodies (101), most of whom are cast in the role of 'Hero'. Citizens appear primarily as 'Beneficiaries' (94 articles) and 'Victims' (22 articles). However, citizens do act as agents in a small number of cases, appearing as 'Heroes' in 8 articles and 'Villains' in 3 articles.

**Limits:** The query does not specify how 'voice' is defined (e.g., direct quotes vs. mentions) and the graph does not provide the specific text of the articles to determine the nature of the agency.

## CS3 When is China cast as hero (global leader), as victim (of trade friction), or as villain (rising coal use)?

Fields: actors, formulations, problems, trade

**LLM judgement of the query:** addresses the question in part. Only the exact name 'China'; Victim counted only with a trade barrier and Villain only with a coal problem, so other cases drop out.

```sparql
SELECT ?year ?role (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?article npf:year ?year .
  ?narrative npf:hasCharacter ?char .
  ?char npf:name "China" .
  ?char npf:role ?role .
  FILTER (
    (?role = "Hero" && (EXISTS { ?narrative npf:hasFormulation ?f . ?f npf:formulation "china_global_leadership" })) ||
    (?role = "Victim" && (EXISTS { ?narrative npf:hasTrade ?t . ?t npf:kind "trade_barrier" })) ||
    (?role = "Villain" && (EXISTS { ?narrative npf:hasProblem ?p . ?p npf:problem "coal_or_emissions" }))
  )
}
GROUP BY ?year ?role
ORDER BY DESC(?n)
```

Result: 12 rows ([table](tables/CS3.csv))

**Answer:** China is most frequently cast as a hero across several years, peaking in 2024 with 26 articles, followed by 2025 (18), 2026 (16), 2022 (12), 2021 (10), and 2023 (10). The role of villain appears less frequently, with the highest count in 2023 (3 articles) and smaller numbers in 2022, 2025, 2021, and 2020. There are no records in the table showing China cast as a victim of trade friction.

**Limits:** The query and graph do not provide data for the 'Victim' role and do not include articles from years not listed in the results.

## CS4 Did the 2021-22 power-rationing episodes shift the framing toward "security first"?

Fields: priority, problems

**LLM judgement of the query:** addresses the question in part. Restricted to 2021-22, so there is no baseline to show a shift.

```sparql
SELECT ?year ?priority (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?article npf:year ?year .
  ?narrative npf:hasPriority ?priorityNode .
  ?priorityNode npf:position ?priority .
  FILTER (?year >= 2021 && ?year <= 2022)
}
GROUP BY ?year ?priority
ORDER BY DESC(?n)
```

Result: 8 rows ([table](tables/CS4.csv))

**Answer:** The data shows a slight increase in the 'security_first' framing, rising from 4 articles in 2021 to 8 articles in 2022. Conversely, 'climate_first' framing decreased from 6 articles in 2021 to 4 articles in 2022. However, the dominant category remained 'not_raised' in both years, with 53 articles in 2021 and 58 in 2022.

**Limits:** The query does not specify if the articles are linked to power-rationing episodes specifically, only by year. It also cannot show the qualitative shift in language within the articles.

## TT1 Which problems are openly acknowledged (curtailment, grid monopoly, coal dependence), and who proposes which solution?

Fields: actors, problems

**LLM judgement of the query:** addresses the question in part. Groups by free-text solution and person name, mostly n=1, cut at 50 rows.

```sparql
SELECT ?problem ?solution ?proposerName (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasProblem ?problemNode .
  ?problemNode npf:problem ?problem .
  ?problemNode npf:solution ?solution .
  ?problemNode npf:raisedBy ?proposer .
  # Filter for the specific problems mentioned in the question
  # curtailment/grid monopoly -> grid_or_market_barrier, coal dependence -> coal_or_emissions
  FILTER(?problem = "grid_or_market_barrier" || ?problem = "coal_or_emissions")
  # Get the name of the proposer (Character or Speaker node)
  ?proposer npf:name ?proposerName .
  # Link back to article for counting
  ?narrative npf:article ?article .
}
GROUP BY ?problem ?solution ?proposerName
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/TT1.csv))

**Answer:** The rows show that both 'coal_or_emissions' and 'grid_or_market_barrier' are acknowledged problems. For coal dependence, proposed solutions include a three-year action plan by the National Development and Reform Commission, hydrogen energy investment by Sinopec, and a phase-out of unabated coal-fired power by 2040 proposed by Singapore. For grid and market barriers, solutions include the Qinghai-Henan UHV DC project proposed by Yang Jining, comprehensive energy market reform by Yan Shijun, and expanding transmission and distribution capacity proposed by BP.

**Limits:** The query does not explicitly distinguish between 'curtailment' and 'grid monopoly' as they are grouped under 'grid_or_market_barrier'. The graph cannot show if these solutions were successfully implemented or their specific outcomes.

## TT2 Where do expert or market-oriented voices diverge from official lines?

Fields: actors, sectors, priority, problems

**LLM judgement of the query:** addresses the question in part. Counts problems in articles that merely contain an expert or firm actor, and has no official side.

```sparql
SELECT ?actorType ?problem (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?narrative npf:hasActor ?actor .
  ?actor npf:actorType ?actorType .
  ?narrative npf:hasProblem ?problemNode .
  ?problemNode npf:problem ?problem .
  FILTER(?actorType = "expert_or_ngo" || ?actorType = "private_firm")
}
GROUP BY ?actorType ?problem
ORDER BY DESC(?n)
LIMIT 50
```

Result: 16 rows ([table](tables/TT2.csv))

**Answer:** Expert and NGO voices most frequently highlight problems related to coal or emissions (126 articles) and cost or financing (91 articles). Private firms also focus heavily on coal or emissions (79 articles) and cost or financing (67 articles). Other notable areas of focus for these actors include grid or market barriers, which are mentioned by experts/NGOs in 65 articles and private firms in 45 articles.

**Limits:** The query only lists problems associated with expert and market-oriented actors, but it does not provide the 'official lines' for comparison. Therefore, the data cannot show where these voices specifically diverge from official positions.

## TT3 How is the claim of "global leadership" in the energy transition used diplomatically?

Fields: actors, sectors, formulations

**LLM judgement of the query:** addresses the question in part. Actor types that co-occur with the claim, not who voices it.

```sparql
SELECT ?outletGroup ?actorType (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasFormulation ?formulationNode .
  ?formulationNode npf:formulation "china_global_leadership" .
  ?narrative npf:article ?article .
  ?article npf:outletGroup ?outletGroup .
  ?narrative npf:hasActor ?actorNode .
  ?actorNode npf:actorType ?actorType .
}
GROUP BY ?outletGroup ?actorType
ORDER BY DESC(?n)
```

Result: 32 rows ([table](tables/TT3.csv))

**Answer:** The claim of 'china_global_leadership' is most frequently used in Mainland-PRC-state outlets, particularly in relation to the central leadership (82 articles) and foreign or international actors (56 articles). In Sinosphere-non-PRC outlets, the claim is most often associated with the central leadership (16 articles). Other actors mentioned in Mainland-PRC-state media include experts or NGOs (41 articles) and abstract entities (32 articles).

**Limits:** The data shows the frequency of actor types associated with the claim but does not provide the specific diplomatic context or the actual text of how the claim was used.

## TT4 Which commitments are made, and which are later reported as delivered?

Fields: measures

**LLM judgement of the query:** incorrect. Keeps announced and achieved but drops status from the output, so made and delivered cannot be told apart; free-text groups.

```sparql
SELECT ?measure (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasMeasure ?m .
  ?m npf:measure ?measure .
  ?narrative npf:article ?article .
  ?m npf:status ?status .
  FILTER(?status = "announced" || ?status = "achieved")
}
GROUP BY ?measure
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/TT4.csv))

**Answer:** The rows list various commitments and achievements related to energy and carbon emissions, with the most frequently mentioned being achieving carbon neutrality by 2060 (12 articles) and peaking carbon dioxide emissions by 2030 (7 articles). Other notable commitments include net-zero emissions by 2050 (5 articles) and peaking carbon emissions by 2030 (5 articles). The data also includes specific targets such as reaching 2 million tons of renewable energy hydrogen production by 2030 and deploying US$500 million in concessional capital for energy transition.

**Limits:** The query filters for both 'announced' and 'achieved' statuses but does not distinguish between them in the results, making it impossible to tell which specific commitments were actually delivered. Additionally, the graph does not provide the dates when these statuses were reported.

## EC1 What causal mechanisms are claimed (e.g. the energy transition as a "new growth engine")?

Fields: actors, causal_claims

**LLM judgement of the query:** addresses the question in part. Free-text cause-effect pairs, each n<=2.

```sparql
SELECT ?cause ?effect (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasCausalClaim ?claim .
  ?narrative npf:article ?article .
  ?claim npf:cause ?cause .
  ?claim npf:effect ?effect .
}
GROUP BY ?cause ?effect
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/EC1.csv))

**Answer:** The rows identify various causal mechanisms, including economic drivers such as large-scale equipment updates and consumer goods trade-in policies leading to the new energy vehicle industry becoming an engine for economic growth, and investment in assembly lines creating approximately 2,000 jobs. Environmental mechanisms are highlighted, such as the low-carbon transition creating new development opportunities (n=2) and the combustion of fossil fuels being the primary source of human-activity CO2 emissions. Additionally, geopolitical and strategic factors are noted, such as the Russia-Ukraine conflict causing a dip in supplies and a hike in natural gas prices (n=2).

**Limits:** The query and graph cannot show the specific articles where these claims originated or the strength of the evidence supporting these causal links.

## EC2 Who bears the cost of pricing reforms: consumers, generators or the grid?

Fields: actors, sectors, measures

**LLM judgement of the query:** addresses the question in part. Proxy only: harmed plot targets in articles with a price-related measure; the schema has no cost-bearer field.

```sparql
SELECT ?characterName (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?narrative npf:hasMeasure ?measureNode .
  ?measureNode npf:measure ?measureText .
  FILTER(CONTAINS(LCASE(?measureText), "price") || CONTAINS(LCASE(?measureText), "pricing"))
  ?narrative npf:hasPlot ?plot .
  ?plot npf:hasStep ?step .
  ?step npf:hasImpact ?impact .
  ?impact npf:target ?character .
  ?impact npf:effect "harms" .
  ?character npf:name ?characterName .
}
GROUP BY ?characterName
ORDER BY DESC(?n)
LIMIT 50
```

Result: 23 rows ([table](tables/EC2.csv))

**Answer:** The data shows that pricing reforms are associated with harms across all three groups: the public and consumers (each appearing in 1-2 articles), the power grid and power system (each appearing in 1-2 articles), and generators such as coal power, renewable energy developers, and fossil energy companies (each appearing in 1 article). Specifically, 'the public' and 'Power System' are the most frequently mentioned affected parties, each appearing in 2 articles. Other impacted entities include industrial users and energy-intensive enterprises.

**Limits:** The query only identifies entities explicitly linked to a 'harms' effect and cannot quantify the actual financial cost or the relative magnitude of the burden borne by each group.

## EC3 What are the distributional effects on coal regions and workers?

Fields: sectors, problems, public

**LLM judgement of the query:** addresses the question in part. Keyword match on character names (coal, worker, miner); ignores the problems and public fields the question extracted.

```sparql
SELECT ?role ?portrayal (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasCharacter ?character .
  ?character npf:name ?name .
  FILTER(CONTAINS(LCASE(?name), "coal") || CONTAINS(LCASE(?name), "worker") || CONTAINS(LCASE(?name), "miner"))
  ?character npf:role ?role .
  ?character npf:portrayal ?portrayal .
  ?narrative npf:article ?article .
}
GROUP BY ?role ?portrayal
ORDER BY DESC(?n)
LIMIT 50
```

Result: 7 rows ([table](tables/EC3.csv))

**Answer:** The data shows a variety of portrayals for characters associated with coal, workers, or miners, with the most frequent being Beneficiaries portrayed neutrally (10 articles) and Villains portrayed negatively (9 articles). Characters with no assigned role were portrayed neutrally in 8 articles. Additionally, there were smaller numbers of Heroes portrayed positively (3), Beneficiaries portrayed positively (3), and Victims portrayed neutrally (2) or positively (1).

**Limits:** The query only counts the frequency of roles and portrayals and does not provide specific details on the actual distributional effects or economic impacts. The graph does not specify which specific coal regions are being discussed.

## EC4 Do the claimed magnitudes hold up against the data?

Fields: measures, causal_claims

**LLM judgement of the query:** needs data outside the corpus. Needs external statistics; the query lists measures and their status.

```sparql
SELECT ?measure_text ?status (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasMeasure ?measureNode .
  ?measureNode npf:measure ?measure_text .
  ?measureNode npf:status ?status .
  ?narrative npf:article ?article .
}
GROUP BY ?measure_text ?status
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/EC4.csv))

**Answer:** The data shows a high frequency of articles discussing carbon goals, with 'dual carbon goals' being the most common measure mentioned as 'implementing' across 20 articles. Several goals for 2060 carbon neutrality and 2030 carbon peaking are listed as 'announced,' with the highest counts being 13 and 8 articles respectively. Additionally, there are mentions of specific targets, such as importing 1.2 gigawatts of low-carbon electricity by 2027 (proposed, 2 articles) and net-zero targets being 'missed_or_delayed' (2 articles).

**Limits:** The query only counts the number of articles associated with specific measure texts and statuses; it does not provide the actual empirical data or metrics needed to verify if the claimed magnitudes were achieved.

## IN1 Which policy events create or destroy value for which subsectors and firms, and when do they take effect?

Fields: actors, sectors, measures

**LLM judgement of the query:** addresses the question in part. Joins every benefit or harm in the plot to every measure (cross product); firms helped or hurt are not linked to measures.

```sparql
SELECT ?year ?sector ?measure ?kind ?status (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?article npf:year ?year .
  ?narrative npf:sectors ?sector .
  ?narrative npf:hasMeasure ?measureNode .
  ?measureNode npf:measure ?measure ;
                npf:kind ?kind ;
                npf:status ?status .
  # To identify value creation/destruction, we look for impacts on characters
  # linked to the narrative's plot steps or measures.
  ?narrative npf:hasPlot ?plot .
  ?plot npf:hasStep ?step .
  ?step npf:hasImpact ?impact .
  ?impact npf:effect ?effect .
  FILTER(?effect = "benefits" || ?effect = "harms")
}
GROUP BY ?year ?sector ?measure ?kind ?status
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/IN1.csv))

**Answer:** The data shows that 'dual carbon goals' (a target) are the most frequent policy event impacting value, particularly for the renewables sector in 2024 (6 articles), 2022 (5 articles), and 2023 (4 articles). Other significant events include 'carbon peak and carbon neutrality' targets affecting renewables and grid_and_storage in 2021, and the 'Implementation Plan for Large-scale Equipment Renewal in Key Energy Fields' affecting grid_and_storage and renewables in 2024. Additionally, the '15th Five-Year Plan for Coal Industry Development' is noted as an announced policy for the coal sector in 2026.

**Limits:** The results do not specify whether the value was created (benefits) or destroyed (harms) for each specific row, nor do they list individual firms.

## IN2 Is a policy only announced, or already implemented?

Fields: measures

**LLM judgement of the query:** addresses the question. Status of policy_or_rule measures.

```sparql
SELECT ?status (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasMeasure ?measure .
  ?measure npf:kind "policy_or_rule" .
  ?measure npf:status ?status .
  ?narrative npf:article ?article .
}
GROUP BY ?status
ORDER BY DESC(?n)
```

Result: 5 rows ([table](tables/IN2.csv))

**Answer:** The data shows that policies are both announced and implemented, with 'implementing' being the most common status across 322 articles. There are 136 articles referring to policies that have been 'announced'. Additionally, the results include 60 proposed, 15 achieved, and 3 missed or delayed policies.

**Limits:** The query does not specify which specific policies are being referred to, nor does it provide the timeline between announcement and implementation.

## IN3 How does foreign demand (e.g. Gulf solar purchases, storage exports) compare with trade barriers (US tariffs, EU disputes)?

Fields: trade

**LLM judgement of the query:** addresses the question. Foreign demand vs trade barrier counts.

```sparql
SELECT ?kind (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasTrade ?trade .
  ?trade npf:kind ?kind .
  ?narrative npf:article ?article .
  FILTER(?kind = "foreign_demand" || ?kind = "trade_barrier")
}
GROUP BY ?kind
ORDER BY DESC(?n)
```

Result: 2 rows ([table](tables/IN3.csv))

**Answer:** The data shows that foreign demand is mentioned more frequently than trade barriers in the news narratives. There are 57 distinct articles associated with foreign demand, compared to 31 articles associated with trade barriers.

**Limits:** The query only provides the count of articles and does not specify the exact nature of the demand (e.g., Gulf solar) or the specific barriers (e.g., US tariffs). It also does not provide a qualitative comparison of the impact of these factors.

## IN4 Which firms are portrayed as heroes in official media, as a signal of state favour?

Fields: actors

**LLM judgement of the query:** addresses the question in part. Hero firms in state media by name; name variants (State Grid, State Grid Corporation of China) are not merged.

```sparql
SELECT ?name (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?article npf:outletGroup "Mainland-PRC-state" .
  ?narrative npf:article ?article .
  ?narrative npf:hasCharacter ?character .
  ?character npf:role "Hero" .
  ?character npf:name ?name .
  ?narrative npf:hasActor ?actor .
  ?actor npf:id ?character .
  ?actor npf:actorType ?type .
  FILTER(?type = "state_firm" || ?type = "private_firm")
}
GROUP BY ?name
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/IN4.csv))

**Answer:** The rows show that Sinopec is portrayed as a hero in the most articles (7), followed by the State Grid Corporation of China (6) and State Grid (5). China Southern Power Grid appears in 4 articles, while Huawei appears in 3. Other firms such as CNPC, BYD, and CNOOC are each mentioned in 2 articles.

**Limits:** The query cannot distinguish between different types of 'heroic' portrayals or provide the specific content of the articles. The graph does not show the total number of articles published by these outlets to provide a relative proportion of favor.

## GV1 How quickly and faithfully is a central policy echoed by provinces and grid subsidiaries?

Fields: actors, measures

**LLM judgement of the query:** addresses the question in part. Local and firm measures per year; whether a specific central policy is echoed needs cross-article matching.

```sparql
SELECT ?year ?issuerLevel (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasMeasure ?measure .
  ?narrative npf:article ?article .
  ?article npf:year ?year .
  ?measure npf:issuerLevel ?issuerLevel .
  FILTER(?issuerLevel IN ("local", "firm"))
}
GROUP BY ?year ?issuerLevel
ORDER BY ?year
```

Result: 13 rows ([table](tables/GV1.csv))

**Answer:** The data shows the number of articles associated with measures issued at the local and firm levels from 2020 to 2026. In 2021, there was a significant increase in activity with 23 articles for firms and 16 for local entities. From 2022 to 2026, the counts remained relatively stable, fluctuating between 8 and 16 articles per year for both levels.

**Limits:** The query and graph do not provide the content of the central policy, the specific dates of its issuance, or a measure of how faithfully the local and firm levels echoed that policy.

## GV2 What implementation problems do local actors report?

Fields: actors, problems

**LLM judgement of the query:** addresses the question in part. Problems raised by local_government actors without a mainland filter, so Singapore and Hong Kong bodies are counted; local grid subsidiaries (state_firm) are left out.

```sparql
SELECT ?problem (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasProblem ?problemNode .
  ?problemNode npf:problem ?problem .
  ?problemNode npf:raisedBy ?speakerNode .
  ?speakerNode npf:name ?name .
  ?narrative npf:article ?article .
  ?narrative npf:hasActor ?actorNode .
  ?actorNode npf:id ?speakerNode .
  ?actorNode npf:actorType "local_government" .
}
GROUP BY ?problem
ORDER BY DESC(?n)
LIMIT 50
```

Result: 6 rows ([table](tables/GV2.csv))

**Answer:** Local actors report several implementation problems, most frequently citing coal or emissions in 5 articles. Local implementation and social or environmental harm are each reported in 3 articles, while cost or financing is mentioned in 2. Grid or market barriers and power shortages are each reported in 1 article.

**Limits:** The query only considers actors typed as 'local_government' and does not include other types of local actors. It also does not provide the specific context or descriptions of these problems beyond the categorized labels.

## GV3 Which counter-narratives circulate abroad, and who voices them?

Fields: actors, formulations, problems

**LLM judgement of the query:** addresses the question in part. Problems raised abroad grouped by person name.

```sparql
SELECT ?cluster ?speakerName (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:inCluster ?cluster .
  ?narrative npf:article ?article .
  ?article npf:outletGroup ?group .
  FILTER(?group = "Non-Sinosphere" || ?group = "Sinosphere-non-PRC")
  ?narrative npf:hasProblem ?problem .
  ?problem npf:raisedBy ?speaker .
  ?speaker npf:name ?speakerName .
}
GROUP BY ?cluster ?speakerName
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/GV3.csv))

**Answer:** Counter-narratives circulating abroad (Non-Sinosphere and Sinosphere-non-PRC) are primarily concentrated in cluster c1, with voices including the International Energy Agency, Global Energy Monitor, Centre for Research on Energy and Clean Air, and Energy Market Authority, each appearing in 3 articles. Other voices in cluster c1 include Marco Rubio, Lindsey Graham, and various Singaporean officials and organizations. A smaller number of voices from these groups appear in cluster c0, such as China (2 articles), Lin Boqiang (2 articles), and Darius Tang (1 article).

**Limits:** The query does not provide the specific textual content or themes of the narratives associated with clusters c0 and c1. It also cannot identify all possible speakers, as the results are limited to the top 50 rows.

## GV4 Is public acceptance or public burden ever mentioned?

Fields: public

**LLM judgement of the query:** addresses the question. Counts public acceptance and burden.

```sparql
SELECT ?mention (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasPublic ?public .
  ?public npf:mention ?mention .
  ?narrative npf:article ?article .
  FILTER(?mention = "acceptance" || ?mention = "burden" || ?mention = "both")
}
GROUP BY ?mention
ORDER BY DESC(?n)
```

Result: 3 rows ([table](tables/GV4.csv))

**Answer:** Both public acceptance and public burden are mentioned in the narratives. Public acceptance is mentioned in 75 articles, while public burden is mentioned in 58 articles. Additionally, there are 13 articles where both are mentioned.

**Limits:** The query and graph do not provide the specific context or sentiment of these mentions within the articles.

## SN1 How is the energy transition fitted into larger ideological frames (ecological civilisation, a community with a shared future for mankind, high-quality development, national rejuvenation)?

Fields: authorities_cited, formulations

**LLM judgement of the query:** addresses the question. Formulation counts; national rejuvenation is not in the schema.

```sparql
SELECT ?formulation (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasFormulation ?formulationNode .
  ?formulationNode npf:formulation ?formulation .
  ?narrative npf:article ?article .
  FILTER(?formulation IN ("ecological_civilization", "shared_future", "high_quality_development"))
}
GROUP BY ?formulation
ORDER BY DESC(?n)
```

Result: 3 rows ([table](tables/SN1.csv))

**Answer:** The energy transition is most frequently associated with the ideological frame of high-quality development, which appears in 137 articles. Ecological civilization is linked to the transition in 22 articles, while a community with a shared future for mankind is mentioned in 15 articles. These figures represent the distribution of these specific formulations across the analyzed news narratives.

**Limits:** The query did not include the 'national rejuvenation' frame, and the graph cannot show the specific context or sentiment of how these frames are used.

## SN2 Who is allowed to voice problems or criticism (market-oriented media, academics, retired officials), and in which coded or hedged language?

Fields: actors, problems

**LLM judgement of the query:** addresses the question in part. Who raises problems, by name and actor type; hedged or coded language is not extracted.

```sparql
SELECT ?name ?actorType (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasProblem ?problem .
  ?problem npf:raisedBy ?speakerNode .
  ?speakerNode npf:name ?name .
  # Join to get the actor type from the Narrative's Actor list
  ?narrative npf:hasActor ?actor .
  ?actor npf:id ?speakerNode .
  ?actor npf:actorType ?actorType .
  ?narrative npf:article ?article .
}
GROUP BY ?name ?actorType
ORDER BY DESC(?n)
LIMIT 50
```

Result: 50 rows ([table](tables/SN2.csv))

**Answer:** The data shows that problems are raised by a variety of actors, most frequently by the central leadership (China: 18, Xi Jinping: 3, State Council: 3) and experts or NGOs (Lin Boqiang: 9, Centre for Research on Energy and Clean Air: 4). Ministry or agency actors also voice problems, including the National Development and Reform Commission (8) and the National Energy Administration (5). Other contributors include foreign or international entities like the International Energy Agency (8) and various state and private firms.

**Limits:** The query and graph do not provide information on the specific language, coding, or hedging used by these actors to voice their criticisms.

## SN3 How do mainland, Hong Kong, Taiwan, Singapore and diaspora Chinese-language outlets differ in vocabulary and framing of the same events?

Fields: formulations, priority, problems

**LLM judgement of the query:** incorrect. Cross product of formulation and problem per outlet group, so combinations are counted, not dimensions.

```sparql
SELECT ?outletGroup ?cluster ?formulation ?problem (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:article ?article .
  ?article npf:outletGroup ?outletGroup .
  ?narrative npf:inCluster ?cluster .
  OPTIONAL { 
    ?narrative npf:hasFormulation ?f .
    ?f npf:formulation ?formulation .
  }
  OPTIONAL { 
    ?narrative npf:hasProblem ?p .
    ?p npf:problem ?problem .
  }
}
GROUP BY ?outletGroup ?cluster ?formulation ?problem
ORDER BY DESC(?n)
```

Result: 196 rows ([table](tables/SN3.csv))

**Answer:** Mainland-PRC-state outlets frequently use formulations such as 'dual_carbon_goals' (22 articles for 'coal_or_emissions') and 'high_quality_development' (18 articles for 'grid_or_market_barrier'). Mainland-PRC-commercial outlets also use 'dual_carbon_goals' and 'high_quality_development', but with lower frequencies, such as 14 articles for 'dual_carbon_goals' regarding 'grid_or_market_barrier'. In contrast, Sinosphere-non-PRC outlets have no listed formulations in the provided rows, focusing instead on problems like 'cost_or_financing' (8 articles) and 'coal_or_emissions' (8 articles).

**Limits:** The table does not provide specific vocabulary (individual words) used by the outlets, only high-level narrative formulations and problem labels. It also does not explicitly break down the 'Sinosphere-non-PRC' group into separate categories for Hong Kong, Taiwan, and Singapore.

## SN4 Do Party organs appear as actors (e.g. Party-building features on SOE work), and how is credit split between the Party, the State Council, ministries and enterprises?

Fields: actors

**LLM judgement of the query:** incorrect. Leaves out central_leadership (the State Council) and counts appearance, not credit.

```sparql
SELECT ?actorType (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasActor ?actor .
  ?actor npf:actorType ?actorType .
  ?narrative npf:article ?article .
  FILTER(?actorType IN ("party", "ministry_or_agency", "state_firm", "local_government"))
}
GROUP BY ?actorType
ORDER BY DESC(?n)
LIMIT 50
```

Result: 4 rows ([table](tables/SN4.csv))

**Answer:** Party organs do appear as actors, though they are the least frequent among the specified categories with 8 articles. State firms are the most prominent actors with 200 articles, followed by ministries or agencies with 133 and local governments with 96. This distribution shows that credit is split heavily toward enterprises and government bodies over the Party.

**Limits:** The query does not specify the State Council as a separate category from ministries or agencies. Additionally, the data shows the frequency of actors but does not provide the specific narrative context or the nature of the 'credit' being split.

## SN5 How does today's transition discourse echo earlier campaigns and slogans (e.g. continuity with or departure from coal-era energy-security narratives)?

Fields: formulations, priority

**LLM judgement of the query:** addresses the question. Formulations by year.

```sparql
SELECT ?year ?formulation (COUNT(DISTINCT ?article) AS ?n)
WHERE {
  ?narrative npf:hasFormulation ?formulationNode .
  ?formulationNode npf:formulation ?formulation .
  ?narrative npf:article ?article .
  ?article npf:year ?year .
  FILTER(?formulation = "energy_security_slogan" || ?formulation = "coal_as_backstop" || ?formulation = "ecological_civilization" || ?formulation = "dual_carbon_goals" || ?formulation = "high_quality_development")
}
GROUP BY ?year ?formulation
ORDER BY ?year
LIMIT 50
```

Result: 30 rows ([table](tables/SN5.csv))

**Answer:** The data shows that 'dual_carbon_goals' emerged as the dominant discourse, peaking in 2021 with 57 articles and remaining high through 2025. Narratives associated with coal-era security, such as 'coal_as_backstop' and 'energy_security_slogan', persist at lower volumes, with 'energy_security_slogan' reaching a peak of 11 articles in 2024. 'High_quality_development' also shows significant presence, increasing from 15 articles in 2021 to a peak of 42 in 2024.

**Limits:** The query only tracks five specific formulations and cannot show the full range of transition slogans or the qualitative nature of the 'echoes' between them.
