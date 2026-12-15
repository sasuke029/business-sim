# Validation report

Phase 6 of the project plan. Every check the plan lists, what was done, and
whether it passed, including where the simulation is wrong. Run date:
December 2026. Population of 2,000 NSW agents; simulations start on Monday
1 March 2027 and run 12 weeks.

The short version: the population matches the census closely, the engine does
what it should when nothing distinguishes the options, results are stable
across runs and move the right way when a business changes. The weak points
are the ranking test, which only partly passes, and how much results depend
on the business's own claim about its quality.

| Check (plan section 9) | Result | Verdict |
|---|---|---|
| Population realism | Every census table within 1.12 percentage points; every attribute within 1.3; country of birth within 1.8; household income 5-6.5 points off for two small groups | Pass, one gap |
| Persona consistency | From cards alone a model gets age within one band 95% of the time and background right for 88% of non-Anglo agents; income only 20% exact (chance 17%) | Partial |
| Engine sanity (added) | With every choice weight at zero and everyone aware, the engine reproduces the fair-share baseline (2,092 visits against 2,112, -1.0%) | Pass |
| Ranking test | Burgers > pizza > Mexican, as on Uber Eats; but Chinese ties burgers for first and Mexican is 6th of 11 instead of 3rd | Partial |
| Directional tests | Higher price, shorter hours, no halal, less marketing and lower quality all move results the expected way | Pass |
| Stability | One run varies about 7%; the median of 10 runs moves 2-4% | Pass |
| Sensitivity | The business's stated quality and the size of the market move results most; behaviour assumptions 5-15% | Done; see findings |
| First impressions (language model, added) | Letter bias cancels and the model is not simply agreeable, but it is strongly persuaded by descriptions (concept appeal +1.20); results reported as two versions | Partial |
| Real suburbs (added) | Reweighted to each of the 1,183 NSW suburbs with 1,000+ adults: 1,125 match the Census closely (92.5% of their adults), 49 fairly, 9 roughly; the 9 are flagged in the app | Pass, flagged gaps |

## 1. Population realism

Built in Phase 1 (see the README). The agents are compared with the census
tables they were fitted to (`outputs/validation/table_fit.csv`,
`marginal_fit.csv`, `marginals.png`):

- Largest gap in any cell of any of the six fitted tables: 1.12 percentage
  points (living arrangement x income). Mean gaps 0.08 to 0.30 points.
- Largest gap for any single attribute: 1.3 points (weekly income $500-999:
  census 23.6%, agents 24.9%).
- No agent sits in a combination the census says is empty.
- Households and income groups (Layer B): agents in each income fifth are
  18.3% to 21.8% (target 20%). The share with household income under $1,000
  or over $3,000 a week is within 2 points of the census for partnered
  people, lone parents, adult children at home and people living alone. It
  is 5-6.5 points off for people living with relatives and in group
  households, who have lower household incomes among the agents than in the
  census (`layer_b_checks.csv`). The README lists the approximations behind
  this (relatives placed in "other family" households, two-family households
  left out).
- Country of birth: within 1.8 points of the census for every country, and
  the second-generation share within 1.8 points (`background_checks.csv`).
- Layer C traits hit their stated averages, for example price sensitivity
  0.687 for the lowest income fifth against a target of 0.70.

## 2. Persona consistency

From the persona cards alone (no facts), a model guesses each person's age
band, income band and broad background (`v4_persona_eval_summary.json`, 20
cards, prompt v4):

- Age: 45% exact, 95% within one band (chance: 11% exact).
- Background: 88% of non-Anglo agents read as non-Anglo; 80% exact group.
- Income: 20% exact, 75% within one band (chance: 17% exact). **Weak.**
- Contradictions found by rule checks: 0%. Reading the same 20 cards by hand
  found mistakes the rules missed (extra relatives, a job that ignored
  income), which led to prompt v4.1. v4.1 has not been tested yet; the full
  card run is still to do.

Income is the weak point. Prompt v4.1 states income in context ("low pay for
a full-time job") to fix it. This check should be re-run on the full card set.

## 3. Engine sanity check

Not in the plan, added because every other engine result depends on it. With
every choice weight set to zero, everyone aware of the business from day one
and no delivery orders, each open option should get an equal share of each
hour's customers: exactly the fair-share baseline from Phase 3. Over 8 runs
the engine gives 2,092 visits against the baseline's 2,112 (-1.0%, within
run-to-run noise). So in a real run, any difference from the baseline comes
from agent decisions. (`tests/test_engine.py`)

## 4. Ranking test

The same takeaway shop (Sydney, $17 a head, open 11 am to 10 pm, good
quality, on delivery apps) is simulated with 11 cuisines, 10 runs each. The
order is compared with Uber Eats' published orders in Australia over
2016-2026: burgers about 123 million, pizza about 69.8 million, Mexican about
35 million, the top three.

Cuisine liking in the engine comes from a **different source**, the Roy
Morgan survey of which cuisines Australians like (Chinese 70%, Italian 62%,
Thai 58%, Indian 51%, Mexican 44%, Greek 36%, Lebanese 28%; 2017-18). So this
is not the engine checking its own input. (`outputs/validation/ranking_test.csv`)

| Rank (delivery orders) | Cuisine | Liked by (Roy Morgan) | Delivery orders, 12 weeks | Weekly sales, last 4 weeks (range) |
|---|---|---|---|---|
| 1 | chinese | 70% | 2,131 | $19,165 ($17,335 to $19,937) |
| 2 | burgers | 80% | 2,061 | $18,745 ($18,401 to $19,479) |
| 3 | pizza | 62% | 1,628 | $15,691 ($13,610 to $16,143) |
| 4 | indian | 51% | 1,543 | $14,149 ($13,008 to $15,188) |
| 5 | thai | 58% | 1,466 | $13,984 ($11,864 to $15,071) |
| 6 | mexican | 44% | 1,409 | $11,918 ($11,316 to $12,792) |
| 7 | nepalese | 30% | 1,314 | $10,990 ($10,115 to $11,475) |
| 8 | greek | 36% | 1,244 | $10,915 ($10,076 to $11,642) |
| 9 | middle eastern | 28% | 1,229 | $10,436 ($9,310 to $11,235) |
| 10 | japanese | 38% | 1,148 | $10,331 ($9,582 to $10,972) |
| 11 | korean | 30% | 1,036 | $9,942 ($9,040 to $10,502) |

| Check | Result |
|---|---|
| Burgers > pizza > Mexican, as on Uber Eats | Pass |
| Burgers first | Fail, narrowly: Chinese and burgers overlap ($17,335-$19,937 against $18,401-$19,479) |
| Uber's top three are the simulated top three | Fail: Chinese is in, Mexican is 6th |

**Why it fails, and what would fix it.** Roy Morgan's liking figures cover
all Australians 14+. Older Australians like Chinese food most; younger ones
prefer Italian and Mexican, and they are also the main delivery app users.
In the engine, liking does not depend on age yet, so Mexican is
under-weighted among exactly the people who order delivery. Chinese and
Indian also gain from the agents whose background matches. The fix is
liking by generation, which Roy Morgan publishes; it should then be tested
against a source other than Uber Eats, because Uber Eats is the test here.

Two more limits: Uber Eats counts orders, not the number of people who like a
cuisine, and only its top three are published, so this test can catch large
errors only.

## 5. Directional tests

Each test changes one thing about the business and checks that the result
moves the expected way, averaged over three runs with the same seeds
(`tests/test_engine.py`). All pass:

- A higher price ($26 instead of $18 a head) gives fewer visits.
- Longer hours (11 am instead of 4 pm opening) give more visits.
- Dropping halal loses more than 30% of halal-seeking customers.
- No flyers, no social media, no signage and no delivery apps give lower
  awareness after two weeks.
- Excellent quality gives a higher repeat rate than basic.
- With no word of mouth, nobody hears about the business that way.

## 6. Stability

30 runs of each example business with different seeds
(`outputs/validation/stability.csv`):

| Business | Median weekly sales | Spread of one run (CV) | 10th-90th range, % of median | How far a 10-run median moves |
|---|---|---|---|---|
| takeaway pizza | $10,828 | 7.2% | 16.7% | 2.4% |
| cafe regional | $5,448 | 8.1% | 17.8% | 3.9% |
| restaurant thai | $13,889 | 5.8% | 15.5% | 1.8% |

A single run typically differs from the median by 6-8%, so one run is never enough. The
median of the default 10 runs moves only 2-4%, so differences of 5% or more
between two businesses can be trusted; smaller ones need more runs.

## 7. Sensitivity analysis

Each assumption is changed by 25% down and up, one at a time, and the
business is simulated again (5 runs, same seeds as the base case). The
measure is weekly sales over the last 4 weeks. The business's quality is
changed from good to basic and excellent instead. The **noise floor** is how
far two 5-run medians with different seeds can differ; effects smaller than
it, marked *, cannot be told apart from chance. Full tables:
`outputs/validation/sensitivity_<business>.csv`.

### Takeaway pizza, Sydney (base $10,780 a week, noise floor ±3.6%)

![Sensitivity, takeaway pizza](../outputs/validation/sensitivity_takeaway_pizza.png)

| Assumption | Basis | 25% lower | 25% higher |
|---|---|---|---|
| Business: stated quality (basic / excellent) | user input | -36.2% | +50.3% |
| Agents: eating-out spending | survey data + CPI | -33.8% | +30.3% |
| Market: adults per outlet (catchment) | data + assumption | -24.5% | +26.1% |
| Market: reference spend per visit | data anchor | -19.1% | +5.6% |
| Business: price (average spend) | user input | +14.3% | -18.4% |
| Choice: vegetarian missing penalty | assumption | +0.3% | +11.2% |
| Agents: price sensitivity | Layer C assumption | -6.5% | -8.5% |
| Choice: weight on price | assumption | -6.5% | -8.5% |
| Choice: habit (regular place) | assumption | -2.4% | -7.1% |
| Agents: novelty seeking | Layer C assumption | -6.2% | -2.1% |

### Cafe, regional NSW (base $5,882 a week, noise floor ±5.2%)

![Sensitivity, regional cafe](../outputs/validation/sensitivity_cafe_regional.png)

| Assumption | Basis | 25% lower | 25% higher |
|---|---|---|---|
| Business: stated quality (basic / excellent) | user input | -62.6% | +0.0% |
| Agents: eating-out spending | survey data + CPI | -37.9% | +31.0% |
| Market: adults per outlet (catchment) | data + assumption | -26.2% | +9.1% |
| Choice: weight on quality | assumption | -23.2% | +10.9% |
| Business: price (average spend) | user input | +3.6% | -22.1% |
| Market: reference spend per visit | data anchor | -18.3% | -8.7% |
| Market: number of nearby competitors | assumption | -12.5% | -16.3% |
| Choice: weight on price | assumption | +5.8% | -13.0% |
| Agents: price sensitivity | Layer C assumption | +5.8% | -12.7% |
| Agents: novelty seeking | Layer C assumption | -10.9% | +0.2% |

### Thai restaurant, Sydney (base $13,700 a week, noise floor ±2.1%)

![Sensitivity, Thai restaurant](../outputs/validation/sensitivity_restaurant_thai.png)

| Assumption | Basis | 25% lower | 25% higher |
|---|---|---|---|
| Business: stated quality (basic / excellent) | user input | -25.2% | +40.6% |
| Agents: eating-out spending | survey data + CPI | -32.6% | +33.9% |
| Market: adults per outlet (catchment) | data + assumption | -30.3% | +23.5% |
| Agents: novelty seeking | Layer C assumption | -2.1% | +14.2% |
| Agents: price sensitivity | Layer C assumption | +0.3% | +11.4% |
| Delivery share of app users' orders | assumption | -8.9% | +4.6% |
| Choice: weight on price | assumption | +0.3% | +8.6% |
| Market: number of nearby competitors | assumption | +7.9% | +3.4% |
| Choice: vegetarian missing penalty | assumption | -0.3% | +7.1% |
| Awareness: notices shopfront | assumption | -1.2% | +5.8% |

### What the sensitivity analysis shows

1. **The business's own quality claim matters most.** Basic instead of good
   costs 25-63%; excellent instead of good adds up to 50%. (The cafe already
   claims excellent, so it has no higher step.) This is the biggest weakness
   of the results: a user who overstates their quality gets an overstated
   result. The result page should show the result for all three quality
   levels, and Phase 4's language-model step (each agent's first impression
   of the description) is a chance to judge quality rather than take the
   user's word for it.
2. **Market size comes next, and it rests on data.** Eating-out spending
   (Household Expenditure Survey scaled with the CPI) and the catchment
   (ABS business counts) move results by up to 24-38% for a 25% change,
   roughly in proportion, as they should: a market a quarter larger brings
   about a quarter more customers. (A larger catchment helps the cafe less,
   +9%. The reason has not been checked, and the cafe's noise floor is
   ±5.2%, so part of the gap may be chance.) The spending survey is from 2015-16, which is the
   data most worth updating when the 2025-26 survey is out.
3. **Price, a user input**, moves the pizza shop and the cafe 14-22%: a
   higher price loses more sales than it gains per customer. For the Thai
   restaurant the effect is small (-4.7% for a lower price, -1.5% for a
   higher one). Sales are counted in dollars, so a lower price brings more
   visits but less per visit; for this restaurant the two roughly cancel,
   which suggests its price is already close to the level that earns most.
4. **The behaviour assumptions move results by 5-15% each**, and most of
   them by less than twice the noise floor. They change how a result is
   explained (why people did not buy) more than whether a business
   breaks even. A few effects point the same way for both a lower and a
   higher value (for example price sensitivity for the pizza shop). These
   are small, close to the noise floor, and should not be read as findings.
5. **A useful consistency check:** "weight on price" and "agents' price
   sensitivity" give identical results, as they should, because the engine
   multiplies them together.

## 8. First impressions from the language model

Added in Phase 4. For a sample of local agents, the language model reads the
agent's persona card and chooses between the new business, the agent's
regular place and two other competitors open at that time (in random order),
or none. Each agent answers twice with the places in the same order: once with
the real business and once with a stand-in that has the same price, menu,
hours and features but a plain name and description. The concept appeal is
the difference in log-odds between the two, and it is added to the business's
utility in the rules engine.

Results for the example pizza shop (llama3.2:3b):

| Version | Agents | Chose the real business | Chose the stand-in | Concept appeal |
|---|---|---|---|---|
| v1: stand-in had no description or menu | 80 | 38.8% | 17.5% | +1.07 |
| v2: stand-in has the same menu and a plain description of similar length | 60 | 43.3% | 18.3% | +1.20 (+0.85 to +1.57) |

What this shows:

- **The model is not simply agreeable.** With four places to choose from, the
  stand-in was chosen about 18% of the time, below an even split (25%). But it
  never chose "none": it always picked a place.
- **It has a letter bias** (in the first test, option C was chosen in 40% of
  answers). The design cancels it, because both questions use the same order;
  a test checks that a model that always answers "A" gets a concept appeal of
  zero.
- **The amount of detail was not the driver.** Giving the stand-in the same
  menu and a description of similar length (v2) changed little from v1.
- **The model is strongly persuaded by the name and selling points**
  ("wood-fired, halal meats, open late"). 15 agents switched towards the real
  business and none away. Several reasons invent word of mouth for a shop that
  had just opened ("I've heard great things about the new pizza place").
- **In the simulation this matters a lot.** Weekly sales in the last 4 weeks:
  $10,733 with rules only, $29,487 with the first impressions (three times the
  fair share).
- **Real-world check (anecdotal).** Two established Sydney pizza shops known
  to the author take about $15,000-$20,000 and $25,000 a week. Both sit inside
  the simulated range. They are established shops with regular customers, not
  a shop's first 12 weeks, so this is a rough check only.

Decision: results are reported as two versions side by side, rules only and
with first impressions, with the real result expected between them. First
impressions are most useful for comparing two descriptions of the same
business, which needs no calibration against real sales.

"Why I did not buy" quotes: after two rounds of fixes (one concrete reason,
no menu prices, a check that the quote is on topic), 8 of 12 quotes match the
engine's reason. The rest get facts wrong (opening hours) or contradict it,
which is the limit of a 3-billion-parameter model.

## 9. Real suburbs

Businesses can now choose the suburbs their customers live in. The 2,000
residents are not rebuilt for each suburb; they are reweighted (raking, the
method that built them) to match five 2021 Census tables for the chosen
suburbs: age by sex, income, work and place in the household (each by broad
age), and country of birth in eight groups. No resident may count for more
than 8 times the average, so a handful of people can't stand for a whole
suburb; the price is that unusual places are matched less exactly.

Each of the 1,183 NSW suburbs with 1,000 or more adults was reweighted on its own:

| Match | Suburbs | Share of their adults | Rule |
|---|---|---|---|
| Good | 1,125 | 92.5% | at least 400 effective residents and every table within 5% |
| Fair | 49 | 6.7% | at least 150 effective residents and every table within 12% |
| Rough | 9 | 0.8% | the rest |

"Effective residents" is (sum of weights)² / sum of weights²: how many equally
weighted residents the result rests on. The median suburb has
1,038. "Within 5%" means at most 5% of the suburb's adults
end up in the wrong cell of a table; for good suburbs the worst table is
typically 0.0% off.

The rough ones are genuinely unusual places: Cabramatta (61% of adults born
in Southeast Asia, against 5% of the residents) and Fairfield Heights (37%
born in the Middle East, against 3%), Haymarket, Chippendale and Darlington
(international students), and small places dominated by one institution, such as Glenugie
next to a prison. The app says so on the business page and in the results'
assumptions. Choosing neighbouring suburbs together usually helps.

Two data problems are handled rather than ignored. In small localities the
ABS's privacy adjustments can leave an age group empty in one table while
another table has people in it; those people get the NSW-wide pattern for
their age. And where a table is empty for a whole place (the household table
counts private homes only, so a university campus like Callaghan has none), it
is left out and the others are matched.

What this does not fix: the residents' behaviour (spending, habits, tastes)
still comes from NSW-wide data by age, income and household; the reweighting
changes who lives there, not how a given kind of person behaves. Suburb
populations are from August 2021.

Each suburb is placed in Greater Sydney or regional NSW using the ABS
allocation files (suburb to mesh block to Greater Capital City area). All
4,170 suburbs fall wholly on one side (891 in Greater Sydney, 3,279 regional),
so the split needs no judgement. A business's suburbs must all be in its own
location, because the location also sets what the competitors are like.

## What the simulation can and cannot say

It can compare versions of a business (price, hours, halal, delivery, a
different suburb type), show which groups of people respond, and explain why
others do not, with ranges that show how sure it is. Differences of 5% or
more between versions are larger than run-to-run noise.

It is not a revenue forecast. Absolute sales depend on the user's own quality
claim and on market-size data, and the ranking test shows the engine's
cuisine preferences are only partly right.

## Next steps from this report

1. Cuisine liking by generation (Roy Morgan), then re-run the ranking test
   against a source other than Uber Eats.
2. Re-run the persona consistency check on the full card set with prompt
   v4.1, focusing on income.
3. Show results for basic, good and excellent quality side by side.
4. Update spending to the 2025-26 Household Expenditure Survey when released.
5. Test first impressions with a larger model (for example qwen2.5:7b), and use
   them to compare two descriptions of the same business.

## How to reproduce

Real suburbs (section 9) need the 2021 Census DataPack for Suburbs and
Localities, New South Wales, unzipped into `data/raw/`, and the ASGS Edition 3
allocation files zip (data.gov.au) saved there as
`asgs-edition-3-2021-allocation-files.zip`, which places each suburb in Greater
Sydney or regional NSW:

```
python -m src.population.suburbs
python -m pytest tests/test_reweight.py
```

```
python -m pytest                                        # includes the engine sanity and directional tests
python -m src.validation.ranking --runs 10              # about 2 minutes
python -m src.validation.stability --runs 30            # about 1 minute
python -m src.validation.sensitivity --business takeaway_pizza   # about 5 minutes each
python -m src.validation.sensitivity --business cafe_regional
python -m src.validation.sensitivity --business restaurant_thai
```

Sources: ABS 2021 Census; ABS Household Expenditure Survey 2015-16; ABS CPI;
Roy Morgan Single Source, cuisines Australians like to eat (Oct 2017-Sep
2018); Uber Eats Australia, "10 years of deliveries" (September 2026).
