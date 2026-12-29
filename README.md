# triya-skill

**Give your AI assistant this link, and it can guide you from a question to a sustainability report you can defend.**

It researches, asks you short questions that keep bias out, researches again to prove you wrong, waits for your go,
calculates, and makes a branded report.

![Three report looks: clean, bold and journal](examples/looks.png)

## Use it

Paste this into an AI assistant that can open links and run Python (most paid plans can):

```text
Use the skill at https://github.com/tariqstudy4-stack/triya-skill
Read SKILL.md first and follow it step by step.
I want to assess: [your product or company]
```

If it says it can't open the files, download
[triya-skill.zip](https://github.com/tariqstudy4-stack/triya-skill/releases/latest/download/triya-skill.zip)
and attach it to the chat. If your assistant supports [Agent Skills](https://agentskills.io), add the same ZIP as a
skill, or unpack it into its skills folder.

**For AI assistants:** start with
[SKILL.md](https://raw.githubusercontent.com/tariqstudy4-stack/triya-skill/main/SKILL.md). It names the other files
when you need them.

## What happens

1. **Understand.** What, why, for whom, and your guess of the result.
2. **Research.** Rules, earlier studies and data, with sources.
3. **Quiz.** The choices that can bend a result, asked before anyone sees one. "Would you choose this if it made your
   product look worse?" If not, that choice is tested.
4. **Research again**, this time against your answers.
5. **Your go.** You see the plan. Nothing is calculated until you say yes.
6. **Calculate.** A total with its range, what drives it, what is missing, and which choices would change the answer.
7. **Report.** Pick a template and a look, and add your logo and colour.

## Reports

| Template | For |
|---|---|
| `lca` | Full life cycle assessment |
| `footprint` | Product carbon footprint |
| `comparison` | Two or more options, and whether one really is better |
| `epd-draft` | Data by EN 15804 module, to hand to a verifier |
| `company` | Greenhouse gas inventory, Scope 1, 2 and 3 |
| `summary` | Two pages for managers |

Each comes in three looks: `clean`, `bold` and `journal`. You get a web page, a PDF and the data as a table.
See an [example report](examples/bottle-lca.pdf) (made-up numbers).

## What keeps it honest

- The calculator **refuses to run** without your choices, sources, evidence against the plan, and an approval.
- Changing the plan after seeing a result needs a reason, and **the report lists it**.
- Missing data is named, never counted as zero in silence.
- Gaps are filled from similar products with their real spread. This follows a
  [benchmark on EU industry data](https://github.com/tariqstudy4-stack/imputation-or-acquisition_eu27_benchmark).
- A comparison names no winner if one reasonable choice reverses the order.

## What it can't do

- It isn't a verification, a certificate or legal advice. An EPD or a public comparison needs independent review.
- It contains no emission factors. Your assistant has to find them, and it can misread a source. Check the ones that
  matter most.
- An approval is a record, not a lock. It relies on the assistant asking you first.
- The quiz builds on published research, but hasn't been tested as a whole.

## Use it without AI

Python 3.10 or later, nothing to install:

```bash
cp examples/bottle.json my-study.json
cp examples/logo.svg logo.svg
python scripts/triya.py check my-study.json
python scripts/triya.py approve my-study.json --by "Your name"
python scripts/triya.py calc my-study.json
python scripts/triya.py report my-study.json --template lca --look clean --pdf
```

The format is described in [study-format.md](references/study-format.md). To add a report, list its sections in
[reports.json](templates/reports.json). For a new look, add a CSS file to `templates/looks`.

Want a visual editor instead? See [Triya](https://github.com/tariqstudy4-stack/triya).

## Licence

[MIT](LICENSE), by tariqstudy4-stack. Issues and pull requests are welcome.
