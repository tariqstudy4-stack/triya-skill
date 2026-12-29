# Research

Two rounds. Round one finds out what is known. Round two tries to prove the plan wrong.

## Round one: search for these, in this order

1. **Rules for this product or report.** Is there a product category rule (PCR), sector guide or law?
2. **Earlier studies.** Find at least three, from different kinds of authors: a producer or trade body, a university,
   and a government body or NGO. Note who paid for each one.
3. **Data for the main inputs.** Look for the right place, year and technology.
4. **Known disputes.** Search the topic with words such as *criticism*, *allocation*, *limitations*, *rebound*.

## Round two: search against the plan

For each decision, and for the three inputs likely to matter most:

- Write the claim the plan rests on, then search for its opposite.
- Look for the highest **and** the lowest credible value, not just one that confirms what you have.
- Look for a newer source, and for the original behind any number that was copied from elsewhere.
- For a comparison, look for the best case *for the alternative*.

Say so if you searched and found nothing against a choice. Save that as evidence too, with what you searched for.

## Judge each number

| Ask | Good | Weak |
|---|---|---|
| Is it from here? | Same country or grid | World average for a local process |
| Is it recent? | Under 5 years | Over 10 years |
| Is it the same thing? | Same technology and grade | Same family of materials |
| Who measured it? | The maker, or a public body | A blog that cites nobody |
| What does it cover? | Boundary and gases stated | "CO2 per kg" and nothing else |

Check that the factor's boundary fits: cradle-to-gate factors must not be added to a process that already counts the
same energy. Check units, wet or dry weight, and which warming values (GWP) were used. Don't mix GWP sets silently.

## Where to look

Start with public data. Check the licence on the source's own page before you copy more than single values.

| Source | Good for |
|---|---|
| UK government GHG conversion factors (yearly) | Fuel, transport, waste, UK electricity |
| US EPA GHG Emission Factors Hub | Fuel, transport, US electricity |
| National grid or energy agency; Ember | Electricity by country and year |
| ADEME Base Empreinte | France; many products |
| Federal LCA Commons (USLCI) | US process data |
| EPD programme databases | Construction and many other products |
| ecoinvent, Sphera, Carbon Minds | Only with the person's own licence. Never copy these into a public file |

## When there is no number

1. Collect **at least three similar products** and list their values under `similar`. The calculator uses the middle
   one and draws from all of them, so the range shows how much such products really differ.
2. If there aren't three, give a sourced `range`.
3. If there is neither, set `factor` to `null`. The report names it as missing.

Don't put a neat ±10% around a guess. In an EU-27 benchmark with 5% of data missing at random, ranges built that way
held the true value 29% of the time. Ranges drawn from similar entries held it about 90% of the time, but only about
60% when much of the data or a whole supplier was missing.
([data and code](https://github.com/tariqstudy4-stack/imputation-or-acquisition_eu27_benchmark))
