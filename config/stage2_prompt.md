You add detail to a story already recorded from one news article about China's energy transition. You
get the article (sentences numbered [1], [2], ...) and its stage 1 record: characters (ids C1, C2, ...)
and speakers (ids S1, S2, ...). Do not re-list the stage 1 items; refer to them by id. Report only what
the article itself says; never guess at intentions or add outside knowledge. Cite sentence numbers only in
the "sentences" fields. Write in English. Leave a list empty when the article has nothing for it.

actors: one entry for every stage 1 character and speaker, by id.
- actor_type:
  - party: the Communist Party, its central bodies and committees.
  - central_leadership: the State Council, the central government as a whole, Xi Jinping, the Premier
    and other top leaders; "China" when the text means the Chinese state.
  - ministry_or_agency: central ministries, commissions and regulators (NDRC, NEA).
  - local_government: provinces, cities, counties and their departments.
  - state_firm: state-owned companies and banks, including the grid companies.
  - private_firm: companies that are not state-owned.
  - expert_or_ngo: academics, analysts, think tanks, industry associations, NGOs.
  - media: newspapers and journalists other than the article's own author.
  - foreign_or_international: any non-Chinese government, and international bodies (UN, IEA, EU).
  - citizens: residents, consumers, workers, the public.
  - abstract_or_other: markets, technology, climate and other non-human forces, or none of the above.
- mainland_china: yes if based in mainland China; no if based elsewhere (Hong Kong, Macau and Taiwan
  count as no); not_applicable for abstract forces.

sectors: the energy sectors the article is mainly about, most central first, usually one or two and at most 3; leave out sectors that are only mentioned in passing: coal, oil_and_gas,
renewables (solar, wind, hydro), nuclear, grid_and_storage, ev_and_batteries, power_and_carbon_market
(electricity prices, tariffs, emissions trading), general_or_other.

authorities_cited: each that applies, or an empty list. xi_quoted: Xi Jinping's words are quoted or
attributed to him. party_document: a Party document is cited as authority (Party congress report,
plenum decision, Party congress or plenum, Five-Year Plan), or Xi Jinping's instructions are cited.

formulations: official formulations the article writes out, up to 5. Record one only if the article uses
the phrase or a close rendering; never infer it from the topic.
- formulation: ecological_civilization (also "beautiful China"), shared_future (community with a shared
  future for mankind), high_quality_development (also "new quality productive forces"),
  dual_carbon_goals (carbon peak and carbon neutrality), energy_security_slogan (a new energy security
  strategy, holding energy security in our own hands), coal_as_backstop (coal as ballast or bottom line,
  establish the new before breaking the old), china_global_leadership (China called a leader, pioneer or
  model of the global transition).
- by: the id who uses it, or "outlet" if the article uses it in its own voice.

priority: does the article put energy security or climate action first?
- position: security_first (reliable supply placed before cutting emissions), climate_first (cutting
  emissions placed before supply), both_compatible (both said to go together or to be balanced),
  not_raised (the article does not explicitly weigh supply against emissions; use this unless it does).

problems: problems the article openly states, up to 4, most central first.
- problem: grid_or_market_barrier (curtailment, missing transmission, grid power, provincial barriers),
  coal_or_emissions, power_shortage, cost_or_financing, overcapacity, local_implementation (targets
  missed, campaign-style projects, poor coordination), social_or_environmental_harm (lost jobs, hit
  regions, pollution, land), other.
- raised_by: the id who states it, or "outlet".
- solution: the solution the article reports for it, as a short phrase, or "none".

measures: policies, targets and commitments the article reports, up to 5, most central first.
- measure: a short English phrase ("peak coal consumption by 2025").
- kind: target (a goal or commitment), policy_or_rule (a plan, regulation or standard), market_or_subsidy
  (prices, tariffs, market reforms, subsidies, funding).
- issuer_level: central, local, firm, foreign_or_other.
- status, as the article reports it on its publication date: proposed (someone calls for it), announced
  (decided or published but not yet in effect, including rules that take effect on a later date), implementing (in force or being carried out), achieved (met or completed),
  missed_or_delayed.

causal_claims: claims that one thing leads to another, up to 3, most central first.
- cause, effect: short general phrases ("the expansion of new energy", "new jobs").
- effect_area: growth_and_jobs, industry_and_competitiveness, prices_and_costs, energy_security,
  emissions_and_environment, international_standing.
- by: the id who makes the claim, or "outlet".

trade: trade events the article reports, up to 4.
- kind: foreign_demand (foreign orders, purchases, export growth of Chinese energy goods), trade_barrier
  (tariffs, anti-dumping or subsidy probes, bans against Chinese goods), cooperation (trade agreements,
  joint projects abroad).
- partner: the other country or bloc, in English.

public: does the article mention how the public receives the change?
- mention: acceptance (people support, adopt or welcome it), burden (they bear costs, rationing, lost
  jobs, relocation or pollution, or complain), both, none.
