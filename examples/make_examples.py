"""Writes the two example studies. Every number and source in them is made up."""
import json
from pathlib import Path

HERE = Path(__file__).parent


def source(n, title, finding, round_=1, stance="data"):
    return {"id": f"E{n}", "title": title, "publisher": "Example source, made up", "year": 2025, "document": "Not a real document",
            "finding": finding, "round": round_, "stance": stance, "opened": True}


def choice(id_, question, options, pick, why, against, flip="yes", by="person"):
    return {"id": id_, "question": question, "options": options, "choice": pick, "why": why, "against": against, "flip": flip, "decided_by": by}


def use(name, amount, unit, factor=None, per=None, source=None, **more):
    return {"name": name, "amount": amount, "unit": unit, "factor": factor, "per": per or unit, "source": source, **more}


bottle = {
    "title": "Reusable or single-use bottles", "kind": "product", "example": True, "language": "en",
    "prepared_by": "Example team", "company": "Northwater", "date": "2026-12-29",
    "goal": {"reason": "Choose which bottle to offer at our events", "audience": "Management", "public": False},
    "functional_unit": "1,000 servings of 0.5 l water at events",
    "boundary": "Raw materials to disposal, washing included; the water itself left out",
    "warming_values": "GWP100, IPCC AR6",
    "guess": {"value": 20, "by": "Example team"},
    "brand": {"name": "Northwater", "logo": "logo.svg", "color": "#0b5c7a"},
    "evidence": [
        source(1, "Aluminium supplier sheet", "Cradle-to-gate factors for six suppliers"),
        source(2, "National conversion factors", "Electricity, transport and waste"),
        source(3, "Plastics data set", "PET bottle grade, cradle to gate"),
        source(4, "Meter readings of the washing line", "Electricity per wash", 1, "data"),
        source(5, "Study of reuse at festivals", "Bottles were reused 40 times on average, not 100", 2, "challenges"),
        source(6, "Search for a higher PET factor", "Found values up to 3.4 kg per kg", 2, "challenges"),
    ],
    "decisions": [
        choice("functional_unit", "What does the bottle do, and how much?", ["One bottle", "1,000 servings"], "1,000 servings", "Both options then do the same job", "Hides how long each bottle lasts"),
        choice("boundary", "Which life stages count?", ["To the factory gate", "To disposal"], "To disposal", "Washing and waste differ between the options", "Needs more assumptions"),
        choice("allocation", "How are shared burdens split?", ["By mass", "By price"], "By mass", "Only offcuts are shared", "Offcuts are worth less than sheet", by="suggested"),
        choice("end_of_life", "What happens after use?", ["All recycled", "Real recycling rate"], "Real recycling rate", "Not every bottle comes back", "Rates vary by city"),
        choice("electricity", "Which electricity?", ["Grid mix", "Our green contract"], "Grid mix", "The contract does not cover event sites", "Ignores what we pay for"),
        choice("data_gaps", "What if data is missing?", ["Leave out", "Similar products"], "Similar products", "Shows the real spread", "The range gets wide"),
        choice("use_of_result", "What will you do with it?", ["Internal choice", "Advertising"], "Internal choice", "We buy next month", "Marketing may still quote it"),
        choice("same_function", "Do both do the same job equally well?", ["Yes", "No"], "Yes, if a bottle is used 50 times", "Our return rate supports about 50 uses", "Festival data shows 40", flip="no"),
    ],
    "processes": [
        {"id": "alu", "name": "Aluminium bottle", "stage": "A3 Manufacturing", "makes": {"name": "Bottle", "amount": 1, "unit": "unit"},
         "uses": [use("Aluminium sheet", 120, "g", 9, "kg", "E1", similar=[6.1, 7.4, 8.8, 9.2, 11.5, 14.0], also={"Acidification (mol H+ eq)": 0.05}),
                  use("Forming electricity", 0.9, "kWh", 0.3, "kWh", "E2", range=[0.24, 0.38], also={"Acidification (mol H+ eq)": 0.001})]},
        {"id": "wash", "name": "Washing", "stage": "B2 Use", "makes": {"name": "Wash", "amount": 1, "unit": "unit"},
         "uses": [use("Washing electricity", 0.012, "kWh", 0.3, "kWh", "E2", range=[0.24, 0.38], amount_range=[0.009, 0.018], primary=True, also={"Acidification (mol H+ eq)": 0.001}),
                  use("Detergent", 0.4, "g", None, "kg")]},
        {"id": "reuse", "name": "Return transport", "stage": "B2 Use", "makes": {"name": "1,000 servings", "amount": 1, "unit": "unit"},
         "uses": [{"name": "Bottle", "amount": 20, "unit": "unit", "from": "alu"}, {"name": "Wash", "amount": 1000, "unit": "unit", "from": "wash"},
                  use("Van", 24, "tkm", 0.25, "tkm", "E2", range=[0.15, 0.4], also={"Acidification (mol H+ eq)": 0.0009}),
                  use("Recycled aluminium", -1.6, "kg", 6, "kg", "E1", range=[4.5, 8], also={"Acidification (mol H+ eq)": 0.03})]},
        {"id": "pet", "name": "PET bottle", "stage": "A3 Manufacturing", "makes": {"name": "Bottle", "amount": 1, "unit": "unit"},
         "uses": [use("PET", 14, "g", 2.7, "kg", "E3", range=[2.2, 3.4], also={"Acidification (mol H+ eq)": 0.008}),
                  use("Blowing electricity", 0.02, "kWh", 0.3, "kWh", "E2", range=[0.24, 0.38], also={"Acidification (mol H+ eq)": 0.001}),
                  use("Waste treatment", 14, "g", 0.9, "kg", "E2", range=[0.4, 1.9], also={"Acidification (mol H+ eq)": 0.0004})]},
    ],
    "products": [{"name": "Reusable aluminium bottle", "process": "reuse", "amount": 1}, {"name": "Single-use PET bottle", "process": "pet", "amount": 1000}],
    "what_if": [
        {"name": "Bottles are used 40 times, as in the festival study", "decision": "same_function", "set": [{"path": ["processes", "reuse", "uses", "Bottle", "amount"], "to": 25}]},
        {"name": "Bottles are used 8 times", "decision": "same_function", "set": [{"path": ["processes", "reuse", "uses", "Bottle", "amount"], "to": 125}]},
        {"name": "Green contract for washing", "decision": "electricity", "set": [{"path": ["processes", "wash", "uses", "Washing electricity", "factor"], "to": 0.03},
                                                                                 {"path": ["processes", "wash", "uses", "Washing electricity", "range"], "to": [0.02, 0.05]}]},
        {"name": "No credit for recycling", "decision": "end_of_life", "set": [{"path": ["processes", "reuse", "uses", "Recycled aluminium", "amount"], "to": 0}]},
    ],
}

company = {
    "title": "Our emissions in 2025", "kind": "company", "example": True, "language": "en",
    "prepared_by": "Example team", "company": "Northwater", "date": "2026-12-29", "year": 2025,
    "goal": {"reason": "Find where to cut first, and answer customer questions", "audience": "Management and customers", "public": True},
    "boundary": "One plant and one office, operational control", "warming_values": "GWP100, IPCC AR6",
    "guess": {"value": 400000, "by": "Example team"}, "brand": bottle["brand"], "scope2_method": "location",
    "evidence": [source(1, "National conversion factors", "Fuel, electricity, transport"), source(2, "Supplier statement, electricity", "Contract mix"),
                 source(3, "Steel producers' declarations", "Factors for four similar steels"),
                 source(4, "Search for missing categories", "Commuting is often larger than office energy", 2, "challenges")],
    "decisions": [
        choice("company_boundary", "Which sites count?", ["Control", "Ownership share"], "Operational control", "We run both sites", "Leaves out the joint venture"),
        choice("scope2", "Contract or grid?", ["Grid in the total", "Contract in the total"], "Grid in the total, contract shown beside it", "Same basis each year", "Hides the benefit of the contract"),
        choice("scope3", "Which value chain categories matter?", ["All 15", "The largest"], "The largest, others explained", "Three cover most of the spend", "Spend is a poor guide to emissions"),
        choice("base_year", "Compared with which year?", ["2022", "2025"], "2025", "First year with full meter data", "No trend yet"),
        choice("data_gaps", "What if data is missing?", ["Leave out", "Similar products"], "Similar products", "Shows the real spread", "Wide range"),
        choice("use_of_result", "What will you do with it?", ["Set a target", "Advertise"], "Set a target", "Board asked for one", "Customers will read it too"),
    ],
    "activities": [
        use("Gas boiler", 420000, "kWh", 0.18, "kWh", "E1", scope=1, category="Heating", range=[0.178, 0.186], primary=True),
        use("Delivery vans", 31000, "l", 2.6, "l", "E1", scope=1, category="Vehicles", range=[2.5, 2.7], primary=True),
        use("Grid electricity", 610, "MWh", 0.3, "kWh", "E1", scope=2, method="location", category="Electricity", range=[0.27, 0.34], primary=True),
        use("Contract electricity", 610, "MWh", 0.05, "kWh", "E2", scope=2, method="market", category="Electricity", range=[0.03, 0.09], primary=True),
        use("Steel sheet", 180, "t", None, "kg", "E3", scope=3, category="1 Purchased goods and services", similar=[1.7, 2.1, 2.3, 2.9]),
        use("Inbound freight", 210000, "tkm", 0.1, "tkm", "E1", scope=3, category="4 Upstream transport", range=[0.07, 0.16]),
        use("Staff commuting", 390000, "km", 0.15, "km", "E1", scope=3, category="7 Employee commuting", range=[0.11, 0.18]),
    ],
    "left_out": [{"category": "11 Use of sold products", "why": "No data yet; planned for next year"}, {"category": "14 Franchises", "why": "The company has none"}],
    "what_if": [{"name": "Contract electricity in the total", "decision": "scope2", "set": [{"path": ["scope2_method"], "to": "market"}]}],
}

for name, study in (("bottle", bottle), ("company", company)):
    (HERE / f"{name}.json").write_text(json.dumps(study, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
