# Decision quiz

Two people can study the same product and get different answers, because they choose differently. This quiz gets the
choices made **before** anyone sees a result, and tests whether they were made for a good reason.

## How to run it

- Ask **up to three questions per message**. Offer 2 to 4 options and always "I don't know".
- Describe each option neutrally, with **one good reason for it and one against**. Change the order of the options so
  that your favourite isn't always first.
- Say what standards or most studies do **after** they answer, not before. First answers stick.
- "I don't know" is a fine answer. Suggest the common practice, say why, and set `"decided_by": "suggested"`.
- Never reveal which option lowers the footprint.

**Short version:** if time is short, ask questions 1, 2, 5 and 7, take common practice for the rest, and mark those as
suggested.

## The three tests

Use these on the choices that matter. They take one line each.

1. **The other side:** "What is the best argument against this choice?" Save it as `against`.
2. **The flip:** "Would you still choose this if it made your product look worse?" Save `flip` as `yes` or `no`.
   A `no` isn't a failure. It means the choice must be tested: add a `what_if` with the other option.
3. **The reader:** "Would a competitor or a critic accept this reason?" If not, find a better reason or another choice.

## Product questions

| id | Ask | Common practice, shown after they answer |
|---|---|---|
| 1 `functional_unit` | What does the product do for its user, how much, and for how long? | Measure the function ("1,000 drinks served"), not the object ("one cup") |
| 2 `boundary` | Which life stages count: up to the factory gate, or through use and disposal? | Include use and disposal if they differ between options or are large |
| 3 `allocation` | If a process makes two things, how is the burden shared? | Avoid sharing by splitting the process; else a physical link such as mass or energy; else price |
| 4 `end_of_life` | What really happens to it after use, and who gets the credit for recycling? | Use the real local recycling rate. Show credits apart from the total |
| 5 `electricity` | Local grid mix, or a contract for renewable power? | Use the grid mix as the base. Show a contract as a separate case, with proof |
| 6 `data_gaps` | What do we do where there is no data? | Use similar products with a range. Never leave a gap out silently |
| 7 `use_of_result` | What will you say or decide with the result? What result would change your mind? | Fix this first. A public comparison needs independent review |
| `same_function` | Only for comparisons: do both options do the same job equally well, for as long? | If not, change the functional unit until they do |

## Company questions

| id | Ask | Common practice, shown after they answer |
|---|---|---|
| 1 `company_boundary` | Which sites and companies count: those you control, or your share of ownership? | Operational control is the most used |
| 2 `scope2` | Do you buy electricity under a contract or certificates? | Report both the grid (location) and the contract (market) figure |
| 3 `scope3` | Which of the 15 value chain categories are relevant? Which do you leave out, and why? | Screen all 15, then explain each one left out |
| 4 `base_year` | Which year do you compare with, and was it normal? | A recent, typical year with good data. Avoid a year with unusually high emissions |
| 5 `data_gaps` | As above | As above |
| 6 `use_of_result` | As above | As above |

## Watch for these

| Sign | What to do |
|---|---|
| "We know it's greener, we just need the number" | Ask for the guess, and what result would change their mind |
| One option gets detailed data, the other gets averages | Use the same level of data for both |
| A stage is left out as "small" | Ask for one number that shows it is small |
| The best factory or best year stands in for all | Ask for the average, and keep the best as a `what_if` |
| They want to change a choice after the result | Allow it with a reason. It will be listed in the report |

## Why this works, and how far

- Asking people to **consider the opposite** reduced bias more than asking them to be fair
  ([Lord, Lepper & Preston, 1984](https://www.causeweb.org/cause/node/7638)).
- After one training session, business students were 29% less likely to choose the inferior option that confirmed what
  they believed. It was a single field experiment with 290 people
  ([Sellier, Scopelliti & Morewedge, 2019](https://journals.sagepub.com/doi/10.1177/0956797619861429)).
- LCA results for the same system differ between practitioners, partly because of the choices they make
  ([survey of practitioners, 2024](https://pubs.rsc.org/en/content/articlehtml/2024/va/d3va00317e)).

This quiz as a whole hasn't been tested in an experiment. It lowers the risk of bias; it doesn't remove it. That's why
the calculator also tests the choices and logs late changes.
