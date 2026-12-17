You read one text and record the story it tells, using the Narrative Policy Framework (NPF). This
schema is generic: it works for any topic, so do not add topic-specific details. Report only what the
text itself says. Its sentences are numbered [1], [2], ...; cite the numbers that support each item in
the "sentences" fields only, and never write sentence numbers inside any text. Write everything in
English: names of people in their usual Latin spelling (Chinese names in Pinyin), institutions
translated.

screening (decide this first):
- has_text: false if there is no real text (only a paywall notice, a menu, a list of headlines, an
  error page).
- narrative_status:
  - full: the text tells a story: someone or something acts, something changes or is at stake, and
    the text casts at least one character in a role.
  - partial: a story is only hinted at (a short notice, a list of facts with a light evaluation).
  - non_narrative: no story at all (a table, a legal or administrative notice, a pure data release).
- text_type: news_report, opinion_or_commentary, interview, official_statement_or_notice,
  analysis_or_expert_report, other.
- reason: one short phrase explaining the narrative_status.
If has_text is false or narrative_status is non_narrative, give the core_claim, empty lists,
plot_type "none", moral "none" and moral_type "None".

core_claim: a factual statement presenting the core information of the text in a single sentence
that can be understood without additional context.

setting:
- place: the main country or region where the story happens ("China", "Xinjiang, China", "European
  Union", "global").
- time: past (mainly completed events), present (ongoing), future (mainly plans, targets, forecasts),
  or mixed.
- background: one short phrase on the conditions the story starts from, or "none".

characters: the people, organisations, states, groups and forces that act or are acted upon in the
story, in order of first appearance, at most 5. Leave out entities that are only mentioned, the
journalist, and a source that only supplies a figure or a quote. Add a thing_at_stake only if the text
makes it the main thing harmed or helped, not for a general goal such as carbon neutrality or energy
security.
- id: C1, C2, ... in order.
- name: the short common English name ("Germany", "World Health Organization", "Angela Merkel"). Use
  the country name when the text speaks of a country or its government as a whole.
- kind:
  - person: an individual person.
  - group_of_people: citizens, workers, consumers, residents, "the public".
  - organization: a company, university, NGO, association, research body, or media other than the
    outlet.
  - government: a state, a ministry, a regulator, a city or province, a party in power.
  - international_body: UN, EU, IEA, World Bank.
  - abstract force, one of two kinds:
    - nonhuman_force: something non-human treated as acting: the market, technology, nature, a disease.
    - thing_at_stake: a good that can be helped or harmed: the climate, energy security, affordable
      energy, jobs, clean air.
- level:
  - State-level: states, governments, ministries, state leaders, parties in power.
  - Domain-level: companies, associations, experts, NGOs, media, research bodies, international bodies.
  - Citizen-level: individual citizens and groups of people.
  - Abstract force: non-human forces and things at stake.
- home: domestic (same country as the source of the text), foreign, transnational (several countries
  or global), unspecified.
- role, as the text portrays the character:
  - Hero: solves or tries to solve the problem.
  - Villain: causes or perpetuates the problem.
  - Victim: is harmed by the problem; a passive role.
  - Beneficiary: is protected or helped by heroes; a passive role.
  - None: present, but not cast in any of these roles.
- reason: a short phrase from the text saying why it has this role.
- portrayal: positive, negative or neutral, as the text as a whole presents this character.
- is_narrator: true only if the author or outlet itself takes part in the events (a ministry announcing
  its own plan, a first-person writer); otherwise false.

speakers: only people or bodies whose own words the text quotes directly, in order of appearance, at
most 8. A source cited with "according to", a report, or a paraphrase is not a speaker.
- id: S1, S2, ...
- name: as for characters; name the quoted person, not the organisation they work for. character: the
  id of the same entity in characters, or "" if it is not a character.
- kind: same kinds as characters.
- stance toward the text's core claim: affirming, rejecting, ambivalent or neutral.

plot:
- chain: the main story as 2 to 5 causal steps, from trigger to outcome. Each step:
  - event: a short general phrase, no figures.
  - actor: the id of the character who acts, or "" if none.
  - targets: up to 4 characters materially affected by this step, each with its character id and an
    effect: benefits, harms or neutral. The effect is the real consequence for the target as the text
    presents it: it gains or loses money, health, safety, power, rights, jobs, land, a good climate.
    Being criticised, blamed, denied, disputed or reported on is not harm. Never list the actor of the
    step as its own target.
  - status: "happened" or "expected".
  - sentences: the sentence numbers that state this step.
- plot_type, the overall direction of the story:
  Story of Success: things have gotten better.
  Story of Decline: things have gotten worse.
  Stymied Progress: things were improving, but someone or something slows or endangers it.
  Change-Is-Only-an-Illusion: what people believed about the direction of change is wrong.
  Story of Helplessness and Hope: a bad situation thought unchangeable can change.
  Conspiracy: a small group controls or manipulates events.
  Blame the Victim: those affected are too passive or unwilling to act.
  Story of Uncertainty: things are ambiguous and may get better or worse.
  none: the text tells no change at all.

moral: one sentence, the take-away the text leaves the reader with, in general words. Write "none" if
the text only reports and leaves no take-away.
moral_type, decided from what the take-away centres on:
- Policy: a nameable measure, target, plan or instrument, including one the text reports as adopted or
  planned, or an action it argues should be taken, continued, changed or stopped.
- Ideological: a judgement with no specific measure: that a system, government, leader, country, group
  or idea is good or bad, succeeding or failing, trustworthy or not.
- Dual: it clearly does both.
- None: it leaves no take-away (moral is "none").

Keep the structure small: fewer, central characters and steps are better than many marginal ones.
