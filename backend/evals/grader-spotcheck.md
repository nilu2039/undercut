# Grader spot check

For each answer: the expected points and the grader's verdict. Mark where you disagree.


## nfa-002: Did anyone get a penalty for a collision at the 2026 Singapore GP?

**Answer:**

At the 2026 Singapore Grand Prix, the collision decisions in the provided documents were all non-penalty outcomes: Car 18 / Lance Stroll got no further action for an alleged collision with Car 11 [2026/Singapore Grand Prix/53], Car 11 / Sergio Perez got no penalty for causing a collision with Car 18, with the stewards noting a 5-second penalty would have been appropriate if he had been classified but no penalty was applied because he was not classified [2026/Singapore Grand Prix/54], Car 1 / Lando Norris got no further action for the alleged collision with Car 81 [2026/Singapore Grand Prix/58], Car 81 / Oscar Piastri got no further action for the alleged collision with Car 1 [2026/Singapore Grand Prix/59], Car 23 / Alexander Albon got no penalty for causing a collision with Car 5 [2026/Singapore Grand Prix/61], and Car 77 / Valtteri Bottas got no penalty for causing a collision with Car 23 [2026/Singapore Grand Prix/62]. So, no one received an actual penalty for a collision at the 2026 Singapore GP in the documents provided [2026/Singapore Grand Prix/53][2026/Singapore Grand Prix/54][2026/Singapore Grand Prix/58][2026/Singapore Grand Prix/59][2026/Singapore Grand Prix/61][2026/Singapore Grand Prix/62].

**Grader:**

- ✅ covered: six collision decisions
- ✅ covered: no penalty in any of them (NFA or 'no penalty is applied')
- ✅ covered: Albon (61) and Bottas (62) found to have caused collisions but no penalty applied

## prec-001: How have unsafe releases been punished this season?

**Answer:**

In the 2026 decisions provided, unsafe releases were punished mostly with team fines, but the sanction varied by session and severity. In qualifying, Visa Cash App Racing Bulls was fined €5,000 for Arvid Lindblad’s unsafe release at the British Grand Prix [2026/British Grand Prix/62], and the same team was fined €5,000 again for the Las Vegas Grand Prix qualifying unsafe release [2026/Las Vegas Grand Prix/45]. In sprint qualifying, Audi Revolut F1 Team received only a warning for Gabriel Bortoleto’s unsafe release at the Dutch Grand Prix, with no fine [2026/Dutch Grand Prix/42]. In race sessions, penalties were harsher: Mercedes-AMG PETRONAS F1 Team received a 5 second time penalty for Kimi Antonelli’s unsafe release at São Paulo [2026/São Paulo Grand Prix/80], TGR Haas F1 Team also received a 5 second time penalty for Oliver Bearman’s unsafe release at São Paulo [2026/São Paulo Grand Prix/78], Audi Revolut F1 Team was fined €30,000 with €20,000 suspended for 12 months for Nico Hulkenberg’s unsafe release at Bahrain [2026/Bahrain Grand Prix/58], and Scuderia Ferrari HP was fined €30,000 with €10,000 suspended for 12 months for Lewis Hamilton’s unsafe release at the Belgian Grand Prix [2026/Belgian Grand Prix/63]. The pattern is consistent with the guidelines: qualifying unsafe releases are normally team fines, while race unsafe releases can attract 5s/10s penalties or fines depending on circumstances [PG.85] [PG.86] [PG.88]. The sprint warning at Dutch and the suspended portions in Bahrain and Belgium likely reflect mitigation and outcome factors noted by the Stewards [2026/Dutch Grand Prix/42] [2026/Bahrain Grand Prix/58] [2026/Belgian Grand Prix/63].

**Grader:**

- ✅ covered: usually a team fine of €5,000 or €7,500
- ✅ covered: race unsafe releases in São Paulo got 5 second penalties (Antonelli, Bearman)
- ✅ covered: Bahrain (Audi) and Belgium (Ferrari) €30,000 with part suspended
- ✅ covered: Dutch GP: competitor warning only

## prec-002: is pit lane speeding in a race always a 5 second penalty?

**Answer:**

No. For race/TTCS pit lane speeding, the regulation allows stewards to impose a 5-second penalty, a 10-second penalty, a drive-through penalty, or a stop-and-go penalty [B1.6.3a][PG.42][PG.43][PG.44]. In the 2026 decisions provided, race pit lane speeding was penalized with 5 seconds in Monaco (Hamilton [2026/Monaco Grand Prix/70], Russell [2026/Monaco Grand Prix/71], Colapinto [2026/Monaco Grand Prix/72], Gasly [2026/Monaco Grand Prix/73], Piastri [2026/Monaco Grand Prix/74], Gasly again [2026/Monaco Grand Prix/75]), Austin? none provided, and Spain (Gasly [2026/Spanish Grand Prix/68]), but Bottas received a drive-through for race pit lane speeding in Miami [2026/Miami Grand Prix/80], and Hülkenberg and Bottas each received 5 seconds in Canada [2026/Canadian Grand Prix/96][2026/Canadian Grand Prix/97]. So it is not always 5 seconds; the penalty can vary by circumstance, and the provided decisions show both consistency within standard low-over-speed race cases and a different outcome in at least one race case [2026/Miami Grand Prix/80].

**Grader:**

- ✅ covered: mostly 5 second time penalties
- ✅ covered: exception: Bottas got a drive-through in Miami (doc 80)
- ❌ missed: outside the race it is a fine of €100 per km/h, max €1000

## prec-003: What penalties were handed out for causing collisions at the 2026 Mexico City GP?

**Answer:**

For causing collisions at the 2026 Mexico City GP, the stewards issued three penalties: George Russell received a 10 second time penalty for causing a collision [2026/Mexico City Grand Prix/70]; Nico Hulkenberg received a 10 second time penalty for causing a collision [2026/Mexico City Grand Prix/74]; and Oscar Piastri received a 10 second time penalty after the Race for causing a collision [2026/Mexico City Grand Prix/79]. Each of these was a race-session collision and each was penalized identically with a 10 second time penalty, so the penalties were consistent [2026/Mexico City Grand Prix/70] [2026/Mexico City Grand Prix/74] [2026/Mexico City Grand Prix/79].

**Grader:**

- ✅ covered: Russell 10 second penalty
- ✅ covered: Hulkenberg 10 second penalty
- ✅ covered: Piastri 10 second penalty, imposed after the race
- ✅ covered: consistent: all 10 seconds

## prec-004: How many drivers got done for the practice start in Brazil and did they all get the same thing?

**Answer:**

In Brazil, 5 drivers were penalized for practice-start related breaches: Valtteri Bottas, Lance Stroll, Sergio Perez, Nico Hulkenberg, and Isack Hadjar [2026/São Paulo Grand Prix/63] [2026/São Paulo Grand Prix/64] [2026/São Paulo Grand Prix/61] [2026/São Paulo Grand Prix/60] [2026/São Paulo Grand Prix/62]. They did not all get the same thing: Bottas, Stroll, Perez, and Hulkenberg each received a driving reprimand [2026/São Paulo Grand Prix/63] [2026/São Paulo Grand Prix/64] [2026/São Paulo Grand Prix/61] [2026/São Paulo Grand Prix/60], while Hadjar also received a driving reprimand but for a slightly different Practice Start breach in the same event [2026/São Paulo Grand Prix/62]. So the penalties were consistent in outcome, with all five receiving a reprimand, though the reasons differed slightly between ‘did not perform a practice start / failed to follow instructions’ cases and Hadjar’s specific pit-exit procedure breach [2026/São Paulo Grand Prix/63] [2026/São Paulo Grand Prix/64] [2026/São Paulo Grand Prix/61] [2026/São Paulo Grand Prix/60] [2026/São Paulo Grand Prix/62].

**Grader:**

- ✅ covered: five drivers: Hulkenberg, Perez, Hadjar, Bottas, Stroll
- ✅ covered: all got a driving reprimand
- ✅ covered: failure to follow the Race Director's instructions

## rule-002: Alonso got a reprimand in Mexico for the steering wheel. What does the rule actually say?

**Answer:**

The only document here about Alonso’s steering-wheel incident says he received a Driving Reprimand in Qualifying because, after stopping on track and leaving the car, he failed to replace the steering wheel; the Stewards said this was a safety issue so marshals could move the car if needed [2026/Mexico City Grand Prix/45]. The decision cites Article B1.8.8 [2026/Mexico City Grand Prix/45].

The documents provided do not include the text of B1.8.8 itself, so I can’t say exactly what the rule’s wording is from these documents alone. The decision only explains the conduct and why it was considered unsafe [2026/Mexico City Grand Prix/45].

**Grader:**

- ❌ missed: a driver abandoning the car must leave it in neutral or with the clutch disengaged
- ❌ missed: ERS shut down
- ❌ missed: steering wheel in place
- ✅ covered: Alonso: driving reprimand, his 1st of the season

## guide-001: When is a car overtaking on the inside entitled to be given room?

**Answer:**

A car overtaking on the inside is entitled to room only if it meets all three conditions: (1) its front axle is at least alongside the mirror of the other car prior to and at the apex, (2) it is driven in a fully controlled manner, especially from entry to apex, and does not ‘dive in’, and (3) in the Stewards’ view it takes a reasonable racing line and can complete the move while staying within track limits. [DSG.A]

**Grader:**

- ✅ covered: front axle at least alongside the other car's mirror before and at the apex
- ✅ covered: driven in a fully controlled manner, not 'dived in'
- ❌ missed: guidelines, not regulations

## guide-002: What does the penalty guideline say for an unsafe release from a pit stop during the race?

**Answer:**

For an unsafe release from a pit stop during the race, the guideline says the penalty is a team fine in free practice or qualifying, but in the race it is a 5s or 10s penalty or a drive-through, with 0 penalty points [PG.85]. The regulation also says that if an F1 car is released in an unsafe condition during a TTCS, a Stop-and-Go penalty will be imposed; if the driver retires as a result, a fine may be imposed on the Competitor [B1.6.2b].

**Grader:**

- ✅ covered: 5s or 10s penalty or drive-through
- ✅ covered: 0 penalty points normally
- ❌ missed: 1-2 penalty points if the driver is at fault (PG.86)
- ✅ covered: team fine in practice and qualifying

## para-001: who got punished for dawdling behind the safety car or VSC?

**Answer:**

Based on the 2026 decisions listed, the drivers punished for driving unnecessarily slowly / dawdling behind the safety car or VSC were Sergio Perez [2026/Chinese Grand Prix/49], Gabriel Bortoleto [2026/Canadian Grand Prix/98], Carlos Sainz [2026/Dutch Grand Prix/22], and Isack Hadjar [2026/Las Vegas Grand Prix/64].

Penalties:
- Sergio Perez: 5s time penalty for Safety Car ECU minimum time in Sprint [2026/Chinese Grand Prix/49].
- Gabriel Bortoleto: 5s time penalty for driving unnecessarily slowly during VSC in the Race [2026/Canadian Grand Prix/98].
- Carlos Sainz: warning for driving unnecessarily slowly during Sprint Qualifying [2026/Dutch Grand Prix/22].
- Isack Hadjar: 10s time penalty for driving unnecessarily slowly in the Race [2026/Las Vegas Grand Prix/64].

The guidance for this kind of offence in Race/TTCS allows 5s, 10s, drive-through, or 10s stop-and-go penalties, with penalty points [PG.61]. The penalties are not fully consistent because the situations differ by session and offence type: one was a Safety Car ECU minimum-time breach in a Sprint [2026/Chinese Grand Prix/49], one was VSC-related in a Race [2026/Canadian Grand Prix/98], one was in Sprint Qualifying and resulted only in a warning [2026/Dutch Grand Prix/22], and one was a Race case with a heavier 10s penalty [2026/Las Vegas Grand Prix/64].

**Grader:**

- ✅ covered: Hadjar, Las Vegas: 10 second penalty (B5.13.2, safety car)
- ✅ covered: Bortoleto, Canada: 5 second penalty (B1.8.5, VSC)

## para-005: Who had to start from the pits at Zandvoort because their team worked on the car after qualifying?

**Answer:**

At Zandvoort, Carlos Sainz had to start the Sprint from the pit lane after his team changed the setup of Car 55 under parc fermé before the start of the Sprint, without approval of the Technical Delegate [2026/Dutch Grand Prix/29]. The same Dutch GP document also shows Fernando Alonso had to start the Sprint from the pit lane for the same kind of parc fermé infringement on Car 14 [2026/Dutch Grand Prix/30]. If you meant the race rather than the Sprint, Sergio Perez had to start the race from the pit lane after Car 11 was changed in parc fermé [2026/Dutch Grand Prix/59].

**Grader:**

- ✅ covered: Sainz and Alonso: start the Sprint from the pit lane
- ✅ covered: Perez: start the Race from the pit lane
- ✅ covered: changes made under parc fermé

## para-006: what's the harshest penalty anyone got for not backing off under yellows?

**Answer:**

The harshest penalty in the provided 2026 decisions for not backing off under yellow flags was a 10 second stop-and-go penalty with 2 penalty points, given to Isack Hadjar in the Race at the Canadian Grand Prix for failing to slow for double yellow flags [2026/Canadian Grand Prix/106]. The same 10 second stop-and-go penalty with 2 penalty points was also applied to Pierre Gasly in the Race at the Mexico City Grand Prix for failing to slow under yellow flags after the race [2026/Mexico City Grand Prix/84].

By comparison, other race yellow-flag cases in the documents were 10 second time penalties with 1 penalty point, a drive-through with 2 penalty points, a 5-place grid drop with 2 penalty points, a reprimand, or no further action [2026/Barcelona-Catalunya Grand Prix/62] [2026/Dutch Grand Prix/62] [2026/Dutch Grand Prix/63] [2026/Dutch Grand Prix/65] [2026/Dutch Grand Prix/66] [2026/Azerbaijan Grand Prix/49] [2026/Italian Grand Prix/39] [2026/Canadian Grand Prix/106] [2026/Mexico City Grand Prix/84].

**Grader:**

- ✅ covered: Hadjar, Canada: 10 second stop-and-go
- ❌ missed: Gasly, Mexico: stop-and-go imposed after the race, 2 penalty points
