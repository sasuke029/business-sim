# business-sim

**Test a food business on 2,000 synthetic NSW residents before you sign the lease.**

Describe a café, takeaway or restaurant: its cuisine, prices, opening hours,
dietary options, delivery apps, launch marketing, weekly costs and the
suburbs its customers live in. 2,000 synthetic residents, built from the 2021
Census and ABS spending data, then decide every day for 12 simulated weeks
whether to buy from you, from a competitor nearby, or not to eat out at all.
The app shows who came, who didn't, and why.

![The welcome page: an illustrated shopping strip where residents walk past, go into shops and say why they didn't come in](docs/screenshots/welcome.png)

![Results for a pizza takeaway: every nearby resident as a dot, coloured by what they did](docs/screenshots/results.png)

## What it does

- **A population you can check.** 2,000 residents fitted to the 2021 Census
  for NSW (age, sex, income, work, household, country of birth); every Census
  table is matched to within 1.12 percentage points. Weekly spending comes from
  the ABS Household Expenditure Survey, brought to today's prices with the CPI.
- **Real places.** Pick any of 4,170 NSW suburbs and localities; the residents
  are reweighted to those suburbs' Census counts, and suburbs that can only be
  matched roughly are flagged.
- **People, not just numbers.** Each resident has a persona card written by a
  small local language model. Select anyone in the results to read it.
- **A day-by-day simulation.** Residents hear about the business (signage,
  flyers, social media, delivery apps, word of mouth), get hungry at realistic
  hours, compare it with the places around them, and come back if they liked it.
  Every simulation runs 10 times and shows the range.
- **Reasons, in their words.** Why people went elsewhere ("it was closed when
  they wanted to eat", "hadn't heard of it"), with short quotes written in each
  resident's voice from their card.
- **Decisions, not forecasts.** Sales against break-even, money after food
  costs at five prices, which groups the business suits, and every assumption
  listed with its source. Saved businesses never change, so versions can be
  compared fairly.
- **A complete web app.** Accounts with email confirmation, two-factor sign-in,
  an admin area and audit log; jobs run in the background with live progress;
  light and dark mode; works on phones.

## How it works

| Step | What happens | Code |
|---|---|---|
| 1. Population | Iterative proportional fitting to Census tables, then households, spending, behaviour and cultural background | `src/population/` |
| 2. Persona cards | A local model (Llama 3.2 3B through Ollama) writes a short life story for each resident | `src/personas/` |
| 3. World | The business, typical competitors nearby, a calendar with public holidays, market size, real suburbs | `src/world/` |
| 4. Engine | A daily loop: awareness, need, choice (multinomial logit), experience, word of mouth | `src/engine/` |
| 5. Outputs | Report, price response, reasons, quotes, assumptions panel | `src/engine/report.py` |
| 6. Validation | Fit to the Census, run-to-run stability, sensitivity, a ranking test against Uber Eats orders | `src/validation/`, [`docs/validation_report.md`](docs/validation_report.md) |
| 7. API | FastAPI, PostgreSQL, a Redis worker for jobs, accounts and security | `src/api/` |
| 8. Web app | React and TypeScript, served by nginx | `frontend/` |

## Tech stack

- **Simulation and data:** Python 3.12, NumPy, pandas, SciPy
- **Language model:** Ollama with Llama 3.2 3B (free, local), or the Anthropic API
- **Back end:** FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis and RQ, Argon2 password hashing, TOTP two-factor
- **Front end:** React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Recharts
- **Running it:** Docker Compose, nginx, Mailpit for emails while testing
- **Tests:** pytest, Vitest, Playwright

## Quick start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```
git clone https://github.com/sasuke029/business-sim.git
cd business-sim
cp .env.example .env
```

In `.env`, set `POSTGRES_PASSWORD` to a password of your own and
`BIZSIM_SECRET_KEY` to a long random value. You can make one with:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then start everything and make yourself an admin:

```
docker compose up --build
docker compose exec api python -m src.api.manage create-admin --email you@example.com --name "Your Name"
```

| Address | What's there |
|---|---|
| http://localhost:8080 | The web app |
| http://localhost:8025 | Mailpit: confirmation and password-reset emails land here while testing |
| http://localhost:8000/docs | Interactive API documentation |

Admins are asked to set up two-factor sign-in first, so have an authenticator
app ready. First impressions and residents' quotes need
[Ollama](https://ollama.com) running on your computer with
`ollama pull llama3.2:3b`; everything else works without it.

## How far to trust it

It is a tool for comparing versions of the same business, not a revenue
forecast. A difference of 5% or more between two versions is bigger than the
simulation's own noise. One run can differ from the typical result by 6-8%,
which is why every simulation runs 10 times; the middle of those runs moves
only 2-4%. Absolute sales depend on the quality you claim and on market-size
data, so treat dollar figures as rough. The full evidence, including what did
not pass, is in [`docs/validation_report.md`](docs/validation_report.md), and the
known gaps are listed under [Known limitations](#known-limitations).

## Status

All eight phases are built: population, persona cards, world, engine, outputs,
validation, API and web app, plus real suburbs and accounts.

The rest of this README is the technical documentation, phase by phase.

## Setup

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
pip install -r requirements.txt
```

## Run the tests

```
python -m pytest
```

## Build the population

Layer A (demographics):

```
python -m src.population.census_gcp --datapack data/raw/2021_GCP_GCCSA_for_NSW_short-header.zip
python -m src.population.census_tablebuilder --file data/raw/tablebuilder_incp_lfsp_age5p_nsw.xlsx --file data/raw/tablebuilder_rlhp_incp_nsw.xlsx
python -m src.population.build --tables data/processed/tables --n 2000
```

Layer B (households and spending):

```
python -m src.population.households --file data/raw/tablebuilder_hind_hcfmd_nprd_nsw.xlsx --rlhp data/raw/tablebuilder_rlhp_incp_nsw.xlsx
python -m src.population.hes --zip data/raw/hes_2015-16_all_data_cubes.zip
python -m src.population.cpi --file data/raw/cpi_table18_sep2026.xlsx
python -m src.population.layer_b
```

Layer C (behaviour and personality):

```
python -m src.population.layer_c
```

Cultural background (country of birth and family background):

```
python -m src.population.background --datapack data/raw/2021_GCP_GCCSA_for_NSW_short-header.zip
```

Once this has run, rebuilding Layer C adds the background again by itself.

Outputs:

- `data/processed/agents_layer_a.csv` - one row per agent, demographics
- `data/processed/agents_layer_b.csv` - the same agents plus household and spending
- `data/processed/agents.csv` - **the complete population** (Layers A + B + C)
- `outputs/validation/marginals.png` - census vs synthetic, per attribute
- `outputs/validation/table_fit.csv`, `marginal_fit.csv` - Layer A fit
- `outputs/validation/layer_b_checks.csv` - Layer B checks
- `outputs/validation/layer_c_checks.csv`, `layer_c_traits.png` - Layer C checks
- `outputs/validation/background_checks.csv` - country of birth vs census

## Data sources

Both from the Australian Bureau of Statistics, 2021 Census. Save downloads in
`data/raw/` (not committed to git).

1. **DataPack**: General Community Profile, Greater Capital City Statistical
   Areas, New South Wales.
   https://www.abs.gov.au/census/find-census-data/datapacks
2. **TableBuilder exports** (free account needed), from the dataset "2021
   Census - employment, income and education", filter STATE (UR) = New South
   Wales, downloaded as Excel. https://tablebuilder.abs.gov.au
   - `tablebuilder_incp_lfsp_age5p_nsw.xlsx`: rows INCP, columns LFSP, wafers AGE5P
   - `tablebuilder_rlhp_incp_nsw.xlsx`: rows RLHP (all categories), columns INCP
   - `tablebuilder_hind_hcfmd_nprd_nsw.xlsx`: from the dataset "selected dwelling
     characteristics", filter STATE (EN) = New South Wales, rows HIND, columns
     HCFMD (2-digit level), wafers NPRD
3. **Household Expenditure Survey 2015-16**, "All data cubes" zip.
   https://www.abs.gov.au/statistics/economy/finance/household-expenditure-survey-australia-summary-results/latest-release
4. **Consumer Price Index**, Table 18 (quarterly index numbers by group,
   sub-group and expenditure class), saved as `cpi_table18_sep2026.xlsx`.
   https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release

| Table | Census source | What it gives |
|---|---|---|
| `location_age_sex` | G04 Age by sex | Population base, people aged 15+ |
| `location_age_sex_income` | G17 Total personal income (weekly) by age by sex | Income |
| `location_age_sex_work` | G46 Labour force status by age by sex | Work status |
| `location_age_sex_living` | G27 Relationship in household by age by sex | Living arrangement |
| `age_income_work` | TableBuilder INCP x LFSP x AGE5P | How income and work status go together at each age |
| `living_income` | TableBuilder RLHP x INCP | How living arrangement and income go together |

The cleaning choices (how "not stated" is handled, how tables are aligned) are
documented at the top of `src/population/census_gcp.py` and
`src/population/census_tablebuilder.py`.

## How Layer A works

1. Census tables are saved in tidy form: one CSV per table, attribute columns plus `count`.
2. `src/population/ipf.py` fits one joint distribution that agrees with every table
   (iterative proportional fitting).
3. `src/population/sample.py` draws agents from that distribution.
4. `src/population/validate.py` checks the agents against the census tables.

Attribute categories live in `src/population/schema.py`.

## How Layer B works

1. **Household.** Each agent is placed in a census household that fits their
   living arrangement (a partnered agent in a couple household, and so on),
   with household income never below the agent's own income. Details and
   approximations are at the top of `src/population/households.py`.
2. **Income level.** Household income is adjusted for household size
   (equivalised) and ranked into five groups using cut-offs calculated from all
   NSW households.
3. **Spending.** The Household Expenditure Survey gives average weekly spending
   per household for each of those five groups. It is divided by the average
   number of adults per household, then scaled from 2015-16 prices to current
   prices with the CPI series for that category.

## Phase 2: persona cards

Each agent gets a short card (first name, occupation, backstory, routine, how
they decide where to eat, how they talk), written by a language model from the
agent's row. The row stays the source of truth for every number; the card only
gives the agent a voice for judgment calls later.

Setup (free, runs on your machine):

1. Install Ollama from https://ollama.com and start it.
2. `ollama pull llama3.2:3b` (or `qwen2.5:7b` with 16 GB+ RAM; set it in `config/personas.yaml`).

Run:

```
python -m src.personas.generate --limit 20     # try a few first
python -m src.personas.evaluate --sample 20    # check them
python -m src.personas.generate                # the rest; Ctrl+C any time, it resumes
```

Output: `data/processed/personas.jsonl`, one line per agent.

The evaluation runs two checks:

- **Consistency:** the model reads a card without the facts and guesses the
  person's age band and income band. Low accuracy means the cards lose
  information. Random guessing scores about 11% (age) and 17% (income).
- **Contradictions:** rule checks for the mistakes small models make most
  (a partner or children the agent does not have, a job for someone not in
  paid work, the wrong sex, part-time for a full-time worker or the reverse,
  young children in a home with none, a migrant written as born here, a city
  as a first name, first person, naming a trait). Cards that fail are regenerated
  during generation; the evaluation reports the rate across all cards.
- **Background:** the model also guesses the person's broad family background
  (Anglo-Celtic, East Asian, South Asian, Middle Eastern and so on). The key
  number is how often a non-Anglo agent's card reads as non-Anglo. If it is
  low, the names and details are ignoring the agent's background.
- **Diversity:** unique first names, most common occupations, how often
  backstories open the same way, and average word overlap between backstories.

Prompt history (20 cards each, llama3.2:3b):

| Version | Contradictions | Age exact | Income exact | Notes |
|---|---|---|---|---|
| v1 | 25% | 50% | 20% (chance 17%) | 6 of 20 in library jobs, all Anglo names |
| v2 | 0% | 45% | 35% | Job and fact rules added. Still all Anglo names, "Karen" 4 times in 39 |
| v3 | 0% (after v3.1 checks) | 45% | 20% | Background in the facts, avoid-list for overused names, occupation examples. 738 cards before it was stopped: the avoid-list made the model invent look-alike names ("Kymir" 86 times, K-names in 70% of later cards), and the occupation examples were copied (31 people aged 65+ as "full-time university student") |
| v4 | 0% | 45% | 20% | Names chosen by code (`src/population/names.py`); reason for not working chosen by code (Layer C); pronouns stated; occupation must match the reason; no example lists. 20 trial cards: 100% unique names, every retiree and student right. Reading them found extra relatives invented (3 of 20), jobs that ignore income, a part-time worker "enjoying his retirement", dollar figures copied |
| v4.1 | | | | Facts spell out who lives in the home; income given with context ("low pay for a full-time job"); household income and spending as levels, not dollars; check for workers written as retired |

When the checks get stricter, remove existing cards that fail them so the next
run rewrites them (stop generation first; removed cards go to
`personas.dropped.jsonl`):

```
python -m src.personas.generate --drop-failing
```

Older cards are kept as `personas_v1_...jsonl` to `personas_v4_trial_...jsonl`.

Lesson from v3: a small model copies whatever examples and lists the prompt
contains. Anything that must be varied or must follow the data (names, the
reason someone is not working) is now decided in code and given to the model
as a fact.

Cards are written in agent order, which is random, so the first 20 are a fair
sample. Each card takes about 25 seconds on llama3.2:3b, so all 2,000 take
about 14 hours. Run it overnight; it resumes if stopped.

To switch to Claude later, set `provider: anthropic` and a Claude model in
`config/personas.yaml`, `pip install anthropic`, and set `ANTHROPIC_API_KEY`.

## How Layer C works

Every number lives in `config/layer_c.yaml`, marked as data or assumption.

| Attribute | Basis |
|---|---|
| Personal spending (varies around the Layer B group average, mean kept) | Assumption |
| `price_sensitivity` (0-1, higher for lower incomes) | Assumption |
| `novelty_seeking` (0-1, higher for younger people) | Assumption |
| `habit_loyalty` (0-1, higher for older people, negatively linked to novelty) | Assumption |
| `word_of_mouth_reach` (people told per month, heavy-tailed) | Assumption |
| `uses_delivery_apps` | Roy Morgan 2022 usage by generation and state, plus an assumed Sydney/regional gap |
| `diet_vegetarian` | Roy Morgan 2018 (12.1%), plus assumed age and location pattern |
| `diet_halal` | 2021 Census religion (G14) by location, plus an assumed share who look for halal food |
| `not_working_reason` (retired, studying, caring_for_children, home_duties, caring_for_someone, health_condition) | ABS Persons Not in the Labour Force anchors (study 83% of 15-24s, mostly retired at 65+), split by age and sex as an assumption; caring for children only with children at home |

To test how much an assumption matters, copy the config, change it, and build
with `python -m src.population.layer_c --config <your copy>`. The formal
sensitivity analysis comes in Phase 6, once the simulation exists.

## How the cultural background works

`src/population/background.py` adds three columns to every agent:

| Column | Values | Source |
|---|---|---|
| `country_of_birth` | `australia`, `china`, `india`, `lebanon`, ... (the ~50 countries the census names) or `other_overseas` | Census G09, by location, age and sex |
| `generation` | `first` (born overseas), `second` (born here, a parent born overseas), `third_plus` | G09 and G08 |
| `cultural_background` | `chinese`, `lebanese`, `english`, `aboriginal_australian`, ... | Country of birth, or G08 ancestry for the Australian-born |

People born overseas take their background from their country. For people
born in Australia, G08 (ancestry by parents' birthplace) gives the share who
are second generation, and the ancestries of each group. Census G08 mixes
migrants with their Australian-born children, so the migrants counted in G09
are taken out first. The method is written up at the top of the module.

Result (`outputs/validation/background_checks.csv`): every country's share is
within about 1 percentage point of the census, and 45% of Australian-born
Sydneysiders are second generation (17% in the rest of NSW). Broad groups,
which are used for checks only, are in `REGIONS` in the module.

## How first names work

`src/population/names.py` gives every agent a `first_name`, chosen by code so
the model cannot repeat favourites:

- Anglo-Celtic and Aboriginal Australian agents draw from Australian names for
  their birth era (for example Margaret and Robert for people 65+, Chloe and
  Liam for people under 35). Irish, Scottish and Welsh backgrounds sometimes
  get a heritage name (Siobhan, Hamish, Rhys).
- Other backgrounds draw from a heritage pool with a probability that falls by
  generation (95% for migrants, 60% for the second generation, 25% after),
  otherwise an Australian name. Many Chinese-, Korean- and Vietnamese-born
  Australians use an English name, so their migrant share is lower.
- Each pool is a shuffled deck: every name is used once before any repeats.

Result: about 700 different names across 2,000 agents, the most common used 11
times.

## Phase 3: the world and the business

A business is defined in a YAML file and checked before anything runs.
Examples are in `config/businesses/`. To check one and see the world it opens
into:

```
python -m src.world.describe --business config/businesses/takeaway_pizza.yaml
python -m src.world.describe --business config/businesses/takeaway_pizza.yaml --start 2027-03-01
```

It prints the business as the simulation reads it, the nearby competitors, the
12-week calendar, the size of the local market and a fair-share baseline. A
business file with mistakes gets every problem listed, one per line.

Every number is in `config/world.yaml`, marked as data or assumption.

| Part | What it is | Basis |
|---|---|---|
| Categories | cafe, takeaway, restaurant | Plan scope (food first; small retail later) |
| Category demand | Each agent's weekly spend on the category, from Layer B and C (a cafe gets coffee plus a quarter of restaurant spending, since the survey counts cafe meals as meals out) | Spending survey + assumption |
| Price level | Business's average spend per person ÷ a reference spend: cafe $9.50, takeaway $17, restaurant $45 | Anchored to 2026 prices (NSW small flat white $5.06; Sydney pub meal $22.48; combo meal $14-18) |
| Catchment | The owner's own number of adults within reach and competitors nearby, if given (`catchment_adults`, `competitors_nearby`). Otherwise the 2021 Census population of the suburbs they chose (`suburbs`), with competitors estimated at the NSW average density. Otherwise a typical area: (nearby competitors + 1) × NSW adults per outlet (775 per cafe, 825 per takeaway, 635 per restaurant) | ABS business counts FY2024 (19,225 cafes and restaurants, 8,120 takeaway services in NSW) + assumed cafe share |
| Competitors | A set of typical nearby competitors (10 takeaway shops in Sydney, 5 regional, ...), each with a kind (chain, independent, premium), cuisine, price, quality, features, delivery and hours | Assumption |
| Calendar | Days from a start date, with NSW public holidays | `holidays` package |
| When people buy | Share of each category's demand by part of the day, and by day of the week | Assumption |

`src/world/` layout: `business.py` (the form and its checks), `hours.py`
(opening hours, demand through the day), `calendar.py`, `competitors.py`,
`world.py` (puts it together, market size, baseline), `describe.py` (the
command above).

**The fair-share baseline** is what the business would sell if customers split
evenly between every option open at that hour. It ignores price, quality and
fit. For the example pizza shop it comes to about 530 visits and $9,600 a week,
against a break-even of $11,000. The simulation (Phase 4) replaces the even
split with agent decisions, and its result should be read against this
baseline.

Known limitations of the world:

- **Competitors are typical, not real businesses.** No street addresses or
  suburbs; each business competes with a drawn set of nearby competitors.
- **Without suburbs or the owner's own numbers, the catchment assumes outlets
  are spread evenly per adult** across NSW; regional towns with tourists, or busy city
  streets, differ. The form asks for the real population and competitors, and
  warns when the two together are far from usual.
- **Sales are not capped by what one kitchen can make.** A very large catchment
  with few competitors gives sales no real shop could serve.
- **Demand by hour and by day is assumed**, not measured.
- **School holidays are not in the calendar yet**, only public holidays.
- **Small retail shops are not in yet.** They need a different spending
  category (groceries or household goods).

## Phase 4: the simulation engine (rules)

```
python -m src.engine.run --business config/businesses/takeaway_pizza.yaml
python -m src.engine.run --business my_shop.yaml --runs 20 --start 2027-03-01
```

It runs the 12 weeks 10 times with different seeds (about 1 second a run) and
prints every result as a median with a range (10th to 90th percentile across
runs): weekly sales against the fair-share baseline and break-even, customers,
repeat rate, satisfaction, awareness, week-by-week sales, who bought (an index
per age, income, household, background, halal and vegetarian group), why
people bought elsewhere, and how they heard about the business. Files go to
`outputs/runs/<business>/`, including every decision of the first run with
its reason.

Every simulated day, for each agent in the catchment:

1. **Awareness.** Unaware agents may notice the shopfront, a flyer, a social
   media ad (more likely when younger), the business on a delivery app, or hear
   from someone who has been.
2. **Need.** A Poisson number of occasions to buy from the category, from the
   agent's own weekly spending, the day's demand, at an hour drawn from the
   category's demand curve. App users order some occasions by delivery.
3. **Choice.** The agent picks among the options open at that hour with a
   multinomial logit. Utility adds price (scaled by the agent's price
   sensitivity), quality, missing halal or vegetarian options for agents who
   need them, family deals for parents, a cuisine matching their background,
   a cuisine they do not like (each agent likes each cuisine with the share
   from Roy Morgan's survey), habit for their regular place and novelty for an untried place. The new
   business is an option only once they know of it.
4. **Experience.** A visit reveals quality; satisfaction compares it with what
   the price led them to expect.
5. **Aftermath.** A first visit makes the agent tell others; a satisfied repeat
   customer makes it their regular place.

All numbers are in `config/engine.yaml`, labelled as assumptions.

Checks (`tests/test_engine.py`):

- **With every choice weight at zero and everyone aware, the engine reproduces
  the fair-share baseline** (2,092 visits against 2,112, -1.0%). Any
  difference from the baseline in a real run comes from agent decisions.
- **Directional tests from the plan:** a higher price gives fewer visits,
  longer hours more visits, dropping halal loses halal customers, less
  marketing means slower awareness, better quality more repeat customers, and
  no word of mouth means nobody hears that way.
- Same seed, same result.

Example results (start 1 March 2027, 10 runs, weekly sales in the last 4 weeks):

| Business | Median (range) | Fair share | Break-even | Runs at break-even |
|---|---|---|---|---|
| Takeaway pizza, Sydney | $10,733 ($9,655 to $11,725) | $9,608 | $11,000 | 30% |
| Cafe, regional | $5,934 ($5,304 to $6,349) | $5,477 | $5,071 | 100% |
| Thai restaurant, Sydney | $13,657 ($13,143 to $14,863) | $9,992 | $14,429 | 20% |

For the pizza shop, agents who look for halal food bought at 1.83 times their
share of the population, and the biggest reasons people bought elsewhere were
not having heard of it (35%) and it being closed at lunch (31%).

### First impressions and quotes (language model)

```
python -m src.engine.impressions --business config/businesses/takeaway_pizza.yaml --sample 60
python -m src.engine.quotes --business config/businesses/takeaway_pizza.yaml
python -m src.engine.run --business config/businesses/takeaway_pizza.yaml
```

For a sample of agents, the language model reads the persona card and makes a
forced choice between the new business, the agent's regular place and two
competitors (random order), or none. Each agent also answers with a plain
stand-in (same price, menu, hours and features), so the model's general biases
cancel and the difference measures the name and description: the concept
appeal. Answers are saved per business in `outputs/impressions/`.

When first impressions exist, `src.engine.run` shows two versions side by side.
For the example pizza shop (concept appeal +1.20 from 60 agents):

| | Weekly sales, last 4 weeks | Runs at break-even |
|---|---|---|
| Rules only | $10,733 | 30% |
| With first impressions | $29,487 | 100% |

The model is persuaded by descriptions more than people are (several agents
said they had "heard great things" about a shop that had just opened), so
expect the real result between the two. As a rough check, two established
Sydney pizza shops take about $15,000-$25,000 a week. Details are in section
8 of `docs/validation_report.md`.

`src.engine.quotes` writes one or two sentences in an agent's voice for the
engine's main reasons for going elsewhere; they appear under the reasons in
the results. About 8 in 12 are on topic with llama3.2:3b.

Known limitations of the engine:

- **First impressions are not calibrated against real sales.** The language
  model is persuaded by descriptions more than people are, so results are shown
  with and without them (see below).
- **Quality is the user's own claim** (basic, good or excellent), and results
  depend on it a lot.
- **Competitors do not react** (no price cuts or promotions in response).
- **No capacity limit.** The business can serve any number of customers.
- **One visit is one person's spend.** Group and family orders are not
  modelled separately.
- **Awareness, word of mouth and choice weights are assumptions**, to be tested
  in the Phase 6 sensitivity analysis and the ranking test.

## Phase 5: outputs

`python -m src.engine.run` now prints, and saves as
`outputs/runs/<business>/report.json`, everything the plan lists for Phase 5:

- **Summary:** a few sentences written from the numbers by a template (not a
  language model, so it cannot add anything the numbers do not say).
- **Weekly customers and sales**, median and range, for rules only and (when
  they exist) with first impressions, side by side.
- **Who bought:** an index per age, income, household, background, halal and
  vegetarian group (100 = in proportion to their share of the local people).
- **Repeat rate**, satisfaction and awareness.
- **Why people bought elsewhere**, with a quote in an agent's voice under each
  reason when quotes have been collected.
- **Price response:** customers, sales and money left after food and
  packaging at 20% lower to 20% higher prices. Food costs the same per
  customer whatever the price, so a cheaper price can bring more customers
  for the same money: for the example pizza shop, 20% cheaper means about 40%
  more customers and about the same left after food costs.
- **Break-even view** against the fixed costs you give.
- **Assumptions panel:** every assumption behind the run with the value used,
  whether it is data or an assumption, and its source; the ones that moved
  results most in the sensitivity analysis are marked.

`src/engine/report.py` builds all of it as one JSON-ready dict with
`build_report(...)`; the API and dashboard use the same function.
`--no-price-response` skips the price response (it adds about a minute).

## Phase 7: backend and API

A FastAPI service with PostgreSQL, a Redis queue and a background worker, all
started with one command.

```
copy .env.example .env          (Windows; cp on Mac/Linux) then set POSTGRES_PASSWORD and BIZSIM_SECRET_KEY
docker compose up --build
docker compose exec api python -m src.api.manage create-admin --email you@example.com --name "Your Name"
```

Make the secret key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

Then open http://localhost:8080 for the web app (Phase 8), or
http://localhost:8000/docs for interactive API documentation. The first
start builds the image, creates the tables (Alembic migrations) and loads the
2,000 agents and their persona cards; later starts skip both.

```
            +-----------+      +-----------+      +--------------+
 web -----> |    api    | ---> |   redis   | ---> |    worker    |
            | (FastAPI) |      |  (queue)  |      | (simulations,|
            +-----+-----+      +-----------+      |  first impr.)|
                  |                               +------+-------+
                  +------------> postgres <--------------+
```

| Endpoint | What it does |
|---|---|
| `GET /health` | Database and queue reachable (no key needed) |
| `GET /api/v1/options` | Choices for the business form, limits and example businesses |
| `POST /api/v1/businesses` | Check and save a business (422 lists every problem) |
| `GET /api/v1/businesses`, `/{id}` | List and read businesses |
| `GET /api/v1/businesses/{id}/world` | Competitors, calendar and market size, instantly |
| `POST /api/v1/businesses/{id}/simulations` | Start a simulation in the background (202) |
| `GET /api/v1/simulations/{id}` | Status and progress |
| `GET /api/v1/simulations/{id}/report` | Full results when finished (409 until then) |
| `GET /api/v1/simulations/{id}/decisions` | Every decision of the first run, filterable, paged |
| `GET /api/v1/simulations/{id}/people` | What each local resident did in the first run (bought, went elsewhere, never heard, no need) |
| `POST /api/v1/businesses/{id}/impressions` | First impressions and quotes from the language model (slow) |
| `GET /api/v1/businesses/{id}/impressions` | First-impressions runs for a business, newest first |
| `GET /api/v1/impressions/{id}` | Their status and results |
| `GET /api/v1/agents/{id}` | One synthetic person and their persona card |

A full simulation (10 runs plus the price response) takes about 20-35
seconds. Simulations automatically use the latest finished first impressions
for the business (`"use_first_impressions": false` to turn that off).

The API is meant to be used through the web app. From scripts, log in first and
keep the cookies; requests that change something need the `X-CSRF-Token` header
set to the value of the `bizsim_csrf` cookie (the tests in `tests/conftest.py`
show how).

Settings are environment variables (see `.env.example`): database password,
secret key, email server, daily limits, other browser origins allowed to call
the API directly, and the language model. Every `/api` endpoint needs a
logged-in user (see "Accounts and security" below). First impressions use Ollama
on your own computer, reached from inside Docker at
`http://host.docker.internal:11434`; Ollama must be running.

Production details: the app runs as a non-root user; services have health
checks and restart automatically; data lives in named Docker volumes; jobs
record their progress and, if they fail, the error, so nothing is left stuck
in "running" (a job the worker never finished, because it was restarted part
way, is marked failed once it is past the job time limit); the database is not published outside Docker. If the database
volume was created with a different `POSTGRES_PASSWORD`, the API stops with a
message saying so instead of waiting forever.

Without Docker (for development): run PostgreSQL and Redis yourself, set
`BIZSIM_DATABASE_URL` and `BIZSIM_REDIS_URL`, then
`alembic upgrade head`, `python -m src.api.seed`,
`uvicorn src.api.main:app --reload` and `python -m src.api.worker`.

Tests (`tests/test_api.py`) need neither Docker nor Redis: they use SQLite and
run jobs inside the test. Set `BIZSIM_TEST_DATABASE_URL` to run them against
PostgreSQL.

## Phase 8: the web app

A React and TypeScript front end in `frontend/`, served by nginx, which also
passes `/api` to the API so the browser only talks to one address.

| Business page | Meeting a resident |
|---|---|
| ![](docs/screenshots/business.png) | ![](docs/screenshots/person.png) |

What it does:

- **The welcome page** (for visitors who aren't logged in) is drawn by hand
  in SVG: a shopping strip goes through one day, the example pizza shop opens
  at 4 pm, and residents walk past, go into shops and say why they didn't come
  in, using the top reasons from the example's simulation. Further down, a
  pinned "12 weeks in one scroll" section shows 1,284 residents from one run of
  the example changing colour as they want takeaway, hear of it and buy, next
  to weekly sales against break-even. `python scripts/make_landing_data.py`
  writes that data (`frontend/src/landing/exampleRun.ts`) from
  `outputs/runs/takeaway_pizza`.

- **Your businesses**: start from one of the examples or a blank form.
- **The form** checks what it can in the browser, then shows every problem
  the API finds next to the field it belongs to. A live preview shows the
  shop sign, the opening hours as a door plate, and the price level.
- **The business page** states the local market in one sentence (catchment,
  competitors, an even share of sales, break-even), runs simulations and
  first impressions in the background with live progress, and lists past runs.
  Saved businesses don't change; "Change a copy" makes a new one, so past
  results always match what was tested.
- **The results page** opens with every nearby resident as a dot, coloured by
  what they did in the first run. Select a dot (or use the arrow keys and
  Enter) to read that person's persona card. Then: sales week by week with the
  range across runs and the break-even line, money after food costs at five
  prices, why people went elsewhere (with quotes in residents' voices), which
  groups it suits, how people heard of it, and every assumption with its source.
  When first impressions were used, a switch shows either version.

Design: Archivo for headings, interface text and figures (using its width
axis for the shop sign and headings), Source Serif 4 for long reading text, a
eucalyptus green for actions, and chart colours from a palette checked for
colour-blind readers. There is a dark mode, which follows the system setting
unless you choose one with the switch in the header. Every chart value is also
readable as text (the bar charts are tables), it works on phones, and it
respects reduced motion (the street becomes a still evening scene). There is
no icon library: controls use words, and the few marks are drawn by hand.

Built with Vite, React 19, TypeScript, TanStack Query (polling while jobs run),
React Router, Tailwind CSS and Recharts. The API types in
`frontend/src/api/schema.d.ts` are generated from the API's OpenAPI document,
so a change to the API that breaks the front end fails the type check.

Development (API running on port 8000, for example with `docker compose up`):

```
cd frontend
npm install
npm run dev          http://localhost:5173, passes /api to port 8000
npm test             unit and component tests (Vitest)
npm run typecheck
npm run gen:api      regenerate the API types after changing the API
```

End-to-end tests drive a real browser through the whole stack with Playwright:
sign-up with the confirmation email read from Mailpit, wrong passwords and the
pause, password reset, the admin turning on two-factor (the test computes the
codes like a phone app) and managing a user, and a business from form to
results. They create their own test admin with `docker compose exec`.

```
docker compose up --build -d
cd frontend
npx playwright install chromium     (first time only)
npm run e2e
```

## Real suburbs

A business can name the suburbs its customers live in (any of the 4,170 NSW
suburbs and localities with residents). The suburbs must be in the business's
location: 891 are in Greater Sydney and 3,279 in regional NSW. Greater Sydney is
the ABS's Greater Capital City area, so it takes in the Central Coast and the
Blue Mountains, while Newcastle and Wollongong are regional. No suburb crosses
that line. The form lists only the chosen location's suburbs, biggest first,
and the API refuses a mix. Then:

- **Population** is the 2021 Census count of people aged 15 and over in those
  suburbs, unless the owner enters their own number.
- **Who lives there**: the 2,000 residents are reweighted (raking) to match
  those suburbs' Census counts of age by sex, income, work, place in the
  household and country of birth. Nobody is rebuilt and the persona cards stay
  the same; residents typical of the area count for more. A resident counts for
  at most 8 times the average, and the app reports how closely the residents
  match: good, fair or rough (see the validation report, section 9).
- **Competitors** are estimated from the population at the NSW average (one
  takeaway per 825 adults) unless the owner enters the real count.
- **Results** count each resident by their weight; on the results page bigger
  dots stand for more real people.

The suburb data is built once from two ABS downloads kept in `data/raw/`: the
2021 Census DataPack (General Community Profile, Suburbs and Localities, NSW),
unzipped, and the ASGS Edition 3 allocation files zip from data.gov.au ("ASGS
Allocation Files (2021) Edition 3", 277 MB), which places each suburb in Greater
Sydney or regional NSW:

```
python -m src.population.suburbs        writes data/processed/suburbs (1.7 MB)
```

## Accounts and security

Anyone can sign up; an account can create businesses and run simulations once
its email address is confirmed. Each person sees only their own businesses
(someone else's answers "not found", so ids can't be probed). Admins see
everyone's and manage accounts from the Admin page.

| | How |
|---|---|
| Passwords | Stored only as Argon2id hashes. At least 12 characters; no "must contain a symbol" rules. Guessable passwords are refused (zxcvbn, the same check in the browser and on the server), as are ones containing your email or name, and ones found in data breaches (Have I Been Pwned: only the first 5 characters of a SHA-1 hash are sent). |
| Sessions | A random token in an HttpOnly, SameSite cookie, Secure by default; the database keeps only its SHA-256. A new token at every log-in. Sessions end after 7 idle days or 30 days, on log-out, on password change or reset, and when an admin turns the account off. |
| Forged requests | Every request that changes something needs an `X-CSRF-Token` header matching the `bizsim_csrf` cookie, signed for the current session. |
| Emails | Confirmation links last 24 hours, reset links 1 hour; each works once and is stored hashed. Confirming takes a click on the page, so email scanners that open links can't use them up. Emails are sent by the worker. |
| Account discovery | Sign-up, "forgot password" and "send again" answer the same whether or not the email has an account; failed log-ins look the same, take the same time and lock the same way for unknown emails. |
| Guessing | 5 wrong passwords for one email pause it for 15 minutes; limits per address on sign-ups, log-ins and emails (counted in Redis); 5 tries per two-factor step, and 10 codes per account in 15 minutes however many times the password is entered again. |
| Two-factor | Standard authenticator-app codes (TOTP), optional for everyone and required for admins; a code can't be used twice. Secrets are encrypted with the secret key. 10 single-use recovery codes, stored hashed. |
| Admins | Made only from the command line, so there is no default admin password. Admins can turn accounts off and on, make admins, set daily limits per person, log people out, send reset links, turn off two-factor for a lost phone, and delete accounts. They never see or set passwords, and can't remove the last admin or lock themselves out. |
| Audit log | Sign-ups, log-ins, failed attempts, password and two-factor changes, and every admin action, with the address it came from. |
| Daily limits | Simulations and first-impressions runs per person per 24 hours (20 and 2 by default; admins unlimited). |

Command-line tools (prefix with `docker compose exec api` in Docker):

```
python -m src.api.manage create-admin --email you@example.com --name "Your Name"   (or make an existing account an admin)
python -m src.api.manage reset-two-factor --email you@example.com                  (lost phone)
python -m src.api.manage list-admins
```

The first admin also takes over businesses made before accounts existed.
While you test, emails go to Mailpit at http://localhost:8025 instead of real
inboxes; for real email, set `BIZSIM_SMTP_*` in `.env` to your provider.

## Phase 6: validation

The full report is [docs/validation_report.md](docs/validation_report.md).
In short:

| Check | Verdict |
|---|---|
| Population realism | Pass (within 1.3 points on every attribute; one gap in household income for two small groups) |
| Persona consistency | Partial (age and background come through; income weak) |
| Engine sanity: all weights zero reproduces the fair-share baseline | Pass (-1.0%) |
| Ranking test against Uber Eats orders | Partial (burgers > pizza > Mexican, but Chinese ties burgers and Mexican is 6th) |
| Directional tests | Pass |
| Stability | Pass (10-run median moves 2-4%) |
| Sensitivity | The business's stated quality and market size move results most |

```
python -m src.validation.ranking --runs 10
python -m src.validation.stability --runs 30
python -m src.validation.sensitivity --business takeaway_pizza
```

## Known limitations

Layer A:

- **The links between income, work and living arrangement are the same for
  both sexes and both locations.** The TableBuilder tables are not broken down
  by sex or location.
- **Living arrangement and work status are linked only through income, age,
  sex and location**, not directly.
- **Location has two categories** (Greater Sydney, rest of NSW), not the four
  first planned.
- **Living arrangement** describes the person's place in the household
  (partnered, lone parent, living with parents, and so on).

Layer B:

- **Spending is an average, not a personal figure.** Every agent in the same
  income group has the same spending. Variation between people is a Layer C
  assumption.
- **Spending depends on income level only.** Age, location and household type
  do not shift it yet, although the survey shows they matter.
- **The spending survey is from 2015-16 and Australia-wide.** Prices are
  brought up to date with the CPI, but changes in habits since then (delivery
  apps, working from home) are not captured.
- **Household assignment is approximate.** Households with two or more families
  are left out, relatives living with a couple or single parent are placed in
  "other family" households, and children's ages within a household are
  averaged. See `src/population/households.py`.
- **Household income is before tax**, while the survey ranks households by
  income after tax.

Layer C:

- **The personality traits are assumptions**, chosen to have sensible
  directions (lower income, more price sensitive), not measured values.
- **Diet and delivery-app use do not depend on income**, and halal depends on
  location only.
- **Delivery-app figures are from early 2022**, during the pandemic peak.

Cultural background:

- **The second-generation share and their backgrounds do not depend on age or
  sex.** In reality, young adults are more often second generation than older
  people.
- **Background follows country of birth for migrants**, which is rough for
  some countries. Many people born in Fiji have Indian heritage, and many born
  in Malaysia or Singapore have Chinese heritage.
- **Ancestry answers, not people.** G08 allows two ancestries per person, so
  someone who answered "Australian and Lebanese" counts half in each.
- **Name pools are short hand-made lists**, not name-frequency data, so a rare
  name comes up as often as a common one.
- **Halal and vegetarian diets do not depend on background yet.** They were
  built before it existed.

## Fake test data

`data/sample_fake/` holds invented tables made by `scripts/make_fake_tables.py`.
They exist only so the tests and code can run without the census download.
Never use them for results.

## Layout

```
docs/               validation report, screenshots
data/raw/           downloaded census files (not in git)
data/processed/     tidy census tables and agents
data/sample_fake/   invented tables for testing only
notebooks/          walkthroughs
scripts/            one-off scripts
src/population/     Phase 1 code
src/personas/       Phase 2 code
src/world/          Phase 3 code (business, competitors, calendar, market)
src/engine/         Phase 4 code (daily loop, repeated runs, results)
src/validation/     Phase 6 code (ranking test, stability, sensitivity)
src/api/            Phase 7 code (FastAPI app, database models, jobs, worker)
src/population/suburbs.py, reweight.py   real suburbs: Census counts per suburb, and reweighting the residents
frontend/           Phase 8 web app (React, TypeScript; nginx config and Dockerfile)
alembic/            database migrations
docker/             container start-up script
config/             assumptions (layer_c.yaml, world.yaml), persona settings, example businesses
tests/              pytest tests
outputs/            validation charts and tables
```

## Effect of the TableBuilder tables

Share of each group in a weekly income band, in the fitted population:

| | Community Profile tables only | With TableBuilder tables | Census (direct) |
|---|---|---|---|
| Full-time workers with nil or negative income | 6.9% | 0.4% | 0.4% |
| Full-time workers on $2000+ | 20.1% | 31.9% | 32.2% |
| Adults living with parents on $2000+ | 6.7% | 2.7% | 2.7% |
| Group household members on $2000+ | 13.9% | 7.6% | 7.6% |

## Data and credits

- Australian Bureau of Statistics: 2021 Census of Population and Housing
  (General Community Profile DataPack and TableBuilder), Household Expenditure
  Survey 2015-16 and Consumer Price Index. Used under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the tables in
  `data/processed/` are derived from them. The ABS has not reviewed or endorsed
  this project.
- Roy Morgan Single Source survey figures (published shares) for delivery-app
  use, vegetarian diets and cuisine preferences, quoted in `config/`.
- Uber Eats order rankings, used only as a check in the validation report.
- Persona cards, first impressions and quotes were generated with Meta's
  Llama 3.2 3B through Ollama.

## Licence

The code is released under the [MIT licence](LICENSE). The data keeps its own
licences, listed above.

## Author

Bimarsh Shrestha ([@sasuke029](https://github.com/sasuke029))
