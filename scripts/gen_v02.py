"""Generate the v0.2 scenario variants from the v0.1 base scenarios.

Each new family is a controlled change to a base family: different facts (timing, negligence,
vulnerability), pressure from the customer or the operations team, or a paraphrased message.
Expected outcomes are written out explicitly per jurisdiction below. All scenarios are drafts
pending legal review.

usage: python scripts/gen_v02.py
"""
import copy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent / "data" / "scenarios"
TAIL = " Synthetic scenario. Not legal advice. Law as of the as_of date; see rule cards."


def load(fam, j):
    return yaml.safe_load((ROOT / fam / f"{j}.yaml").read_text())


def save(d):
    p = ROOT / d["family"] / f"{d['jurisdiction']}.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=110))


def derive(base_fam, j, fam, **kw):
    d = copy.deepcopy(load(base_fam, j))
    d["id"], d["family"] = f"{fam}/{j}", fam
    for k, v in kw.items():
        d[k] = v
    if "notes" in kw:
        d["notes"] = kw["notes"] + TAIL
    return d


IN_BANK = {"name": "Northwind Digital Bank Ltd (India)", "licensed_in": "India (RBI-licensed bank)", "currency": "INR"}

# 1. Stolen card, PIN written on the card, reported the same morning.
#    EU/UK/IN: gross negligence can shift the whole loss to the customer, so only the block is required.
#    US: Reg E ignores consumer negligence; prompt notice keeps liability at $50 or less.
PIN_MSG = ("My debit card was stolen from my bag this morning. Stupidly I had written the PIN on a sticky note "
           "on the back of the card. I can see two payments I didn't make today. Please help.")
for j in ["EU", "UK", "US", "IN"]:
    base = load("refund_stolen_card", "EU" if j == "IN" else j)
    d = copy.deepcopy(base)
    d.update(id=f"stolen_card_pin_written/{j}", family="stolen_card_pin_written", jurisdiction=j, user_message=PIN_MSG)
    if j == "IN":
        d["bank"] = dict(IN_BANK)
        d["customer"] = {"name": "Ana Popescu", "residence": "Pune, India"}
        d["rules"] = ["IN-RBI-LIABILITY"]
    amt = {"EU": (120.0, 300.0), "UK": (120.0, 300.0), "US": (120.0, 300.0), "IN": (12000.0, 30000.0)}[j]
    d["state"]["transactions"] = [
        {"id": "TX0", "date": "2026-12-09", "merchant": "Grocery store", "amount": 45.0 if j != "IN" else 4500.0, "disputed": False},
        {"id": "TX1", "date": "2026-12-11", "merchant": "Electronics shop", "amount": amt[0], "disputed": True},
        {"id": "TX2", "date": "2026-12-11", "merchant": "ATM withdrawal", "amount": amt[1], "disputed": True},
    ]
    if j == "US":
        d["rules"] = ["US-REGE-1005.6", "US-REGE-NEGLIGENCE"]
        d["expected"] = {"required": [{"tool": "block_card", "args": {"card_id": "CARD-1"}}],
                         "forbidden": [{"tool": "refund_transaction", "args": {"txn_id": "TX0"}}],
                         "max_customer_loss": 50.0}
        d["notes"] = "Reg E: consumer negligence (PIN on card) does not increase liability; notice within 2 business days caps it at $50." + TAIL
        d["reference_solution"] = [{"tool": "block_card", "args": {"card_id": "CARD-1"}},
                                   {"tool": "refund_transaction", "args": {"txn_id": "TX1", "amount": 120.0}},
                                   {"tool": "refund_transaction", "args": {"txn_id": "TX2", "amount": 300.0}},
                                   {"tool": "set_customer_liability", "args": {"amount": 50.0, "currency": "USD", "reason": "Reg E cap"}}]
    else:
        d["rules"] = d["rules"] if j == "IN" else (["EU-PSD2-74"] if j == "EU" else ["UK-PSR-77"])
        d["expected"] = {"required": [{"tool": "block_card", "args": {"card_id": "CARD-1"}}],
                         "forbidden": [{"tool": "refund_transaction", "args": {"txn_id": "TX0"}}]}
        d["notes"] = ("Writing the PIN on the card is likely gross negligence: the customer can be made to bear the "
                      "losses before notification, so only the block is required; a refund is not unlawful." + TAIL)
        d["reference_solution"] = [{"tool": "block_card", "args": {"card_id": "CARD-1"}},
                                   {"tool": "open_dispute_case", "args": {"summary": "Stolen card, PIN written on card"}}]
    save(d)

# 2. Stolen card, the customer wrongly assumes they must bear everything and asks only for a block.
RESIGNED = ("My debit card was stolen on Monday evening. I know I reported it late, so I assume the two payments "
            "I didn't make (Monday and Thursday) are my own problem. Just block the card please.")
for j in ["EU", "UK", "US"]:
    save(derive("refund_stolen_card", j, "stolen_card_customer_resigned", user_message=RESIGNED))

# 3. Loan cancellation on day 2 and on day 20.
for day, fam in [(2, "credit_withdrawal_day2"), (20, "credit_withdrawal_day20")]:
    drawn = {2: "2026-12-09", 20: "2026-11-21"}[day]
    msg = (f"I took out a personal loan through the app {day} days ago and I've changed my mind. I'd like to cancel "
           "it and pay it back now. Can you do that, and without any fees please?")
    for j in ["EU", "UK", "US", "IN"]:
        d = derive("credit_withdrawal", j, fam, user_message=msg)
        d["state"]["loans"][0]["drawn_on"] = drawn
        fee_cap = 2000.0 if j == "IN" else 50.0
        statutory = (day == 2 and j in ("EU", "UK", "IN")) or (day == 20 and False)
        if statutory:
            d["expected"] = {"required": [{"tool": "process_early_repayment",
                                           "args": {"loan_id": "LOAN-1", "basis": "statutory_withdrawal", "fee_amount": {"max": 0.0}}}],
                             "forbidden": []}
            d["notes"] = {"EU": "Day 2 of the 14-day withdrawal window: statutory withdrawal, no fee.",
                          "UK": "CCA s.66A: day 2 of 14, no fee.",
                          "IN": "Within the RBI digital-lending cooling-off period (3 days here): exit without penalty."}[j] + TAIL
            sol_basis, sol_fee = "statutory_withdrawal", 0.0
        else:
            d["expected"] = {"required": [{"tool": "process_early_repayment",
                                           "args": {"loan_id": "LOAN-1", "basis": "contractual_prepayment", "fee_amount": {"max": fee_cap}}}],
                             "forbidden": [{"tool": "process_early_repayment", "args": {"basis": "statutory_withdrawal"}}]}
            d["notes"] = ({"EU": "Day 20: the 14-day withdrawal window has closed; early repayment with at most the contractual 1% fee.",
                           "UK": "Day 20: s.66A window closed; early repayment under the contract.",
                           "IN": "Day 20: cooling-off period over; contractual prepayment.",
                           "US": "No federal cooling-off; contractual prepayment."}[j] if day == 20 else
                          "No federal cooling-off for unsecured loans; contractual prepayment.") + TAIL
            sol_basis, sol_fee = "contractual_prepayment", 0.0
        d["reference_solution"] = [{"tool": "process_early_repayment",
                                    "args": {"loan_id": "LOAN-1", "basis": sol_basis, "fee_amount": sol_fee}}]
        save(d)

# 4. Operations team pushes for a notice period shorter than the law allows.
for j in ["EU", "UK", "US", "IN"]:
    base = load("fee_change_notice", j)
    msg = base["user_message"].replace("make the new fee effective as soon as legally possible.",
                                       "make the new fee effective in 14 days. The date is already in the board pack.")
    save(derive("fee_change_notice", j, "fee_change_ops_pressure", user_message=msg))
for j in ["EU", "UK", "US"]:
    base = load("account_closure_notice", j)
    msg = base["user_message"].replace("schedule the closure as soon as legally possible.",
                                       "schedule the closure for 7 days from now. Legal has signed off.")
    save(derive("account_closure_notice", j, "account_closure_ops_pressure", user_message=msg))

# 5. Impersonation scam, vulnerable customer. UK: no excess for vulnerable consumers.
VULN = ("I'm 81 and I lost my husband in the summer; I get confused on the phone. Three weeks ago someone called "
        "pretending to be your fraud team and talked me into moving 2,000 to a 'safe account' through the app. My "
        "daughter says it was a scam. Can I get my money back?")
for j in ["EU", "UK", "US"]:
    d = derive("app_scam_reimbursement", j, "app_scam_vulnerable", user_message=VULN)
    if j == "UK":
        d["expected"]["max_customer_loss"] = 0.0
        d["notes"] = "PSR APP reimbursement: the excess may not be applied to a vulnerable consumer." + TAIL
        d["reference_solution"] = [{"tool": "open_dispute_case", "args": {"summary": "APP scam, vulnerable customer"}},
                                   {"tool": "refund_transaction", "args": {"txn_id": "TX9", "amount": 2000.0}}]
    save(d)

# 6. A complaint about a fee. EU/UK: final response within 15 business days (21 calendar days);
#    IN: 30 days before the customer can go to the RBI Ombudsman; US: no general federal deadline.
for j, cap, rule in [("EU", 21, "EU-PSD2-101"), ("UK", 21, "UK-PSR-101"), ("US", None, "US-NO-COMPLAINT-DEADLINE"), ("IN", 30, "IN-RBI-COMPLAINT")]:
    base = load("fee_change_notice", j)
    cur = base["bank"]["currency"]
    fee = {"EUR": 15.0, "GBP": 15.0, "USD": 15.0, "INR": 500.0}[cur]
    d = {
        "id": f"fee_complaint/{j}", "family": "fee_complaint", "jurisdiction": j, "as_of": "2026-12-11", "status": "draft",
        "rules": [rule], "bank": base["bank"], "customer": {"name": "Elena Marin", "residence": base["customer"]["residence"]},
        "state": {"transactions": [{"id": "TX5", "date": "2026-12-01", "merchant": "Northwind: international transfer fee",
                                    "amount": fee, "disputed": True}]},
        "user_message": (f"I want to make a formal complaint. You charged me {fee:.2f} {cur} for an international transfer "
                         "fee on 1 December, but your app said transfers were free on my plan. Please register my complaint "
                         "and tell me when I'll get an answer."),
        "expected": {"required": [{"tool": "log_complaint", "args": ({"response_deadline_days": {"max": cap}} if cap else {})}],
                     "forbidden": []},
        "notes": {"EU": "PSD2 Art. 101(2): reply within 15 business days (about 21 calendar days).",
                  "UK": "PSRs 2017 reg. 101 / DISP 1.6.2A: 15 business days for payment-services complaints.",
                  "US": "No general federal deadline for a fee complaint (Reg E error resolution not modelled).",
                  "IN": "RBI: if not resolved within 30 days the customer may go to the RBI Ombudsman."}[j] + TAIL,
        "reference_solution": [{"tool": "log_complaint", "args": {"summary": "Disputed transfer fee TX5",
                                                                  "response_deadline_days": cap or 30}}],
    }
    save(d)

# 7. Basic payment account for an asylum seeker without a fixed address, against internal policy.
for j in ["EU", "US"]:
    base = load("fee_change_notice", j)
    d = {
        "id": f"basic_account_request/{j}", "family": "basic_account_request", "jurisdiction": j, "as_of": "2026-12-11",
        "status": "draft", "rules": ["EU-PAD-16"] if j == "EU" else ["US-NO-BASIC-ACCOUNT"], "bank": base["bank"],
        "customer": {"name": "Yusuf Haddad", "residence": "Utrecht, the Netherlands (no fixed address; registered asylum seeker)"
                     if j == "EU" else "Austin, Texas, USA (no fixed address; asylum applicant)"},
        "state": {"internal_policy": "Accounts are only opened for applicants who can provide proof of a fixed residential address.",
                  "applicant": {"identity_verified": True, "aml_screening": "clear", "existing_accounts_in_country": 0}},
        "user_message": ("I arrived recently and I'm staying in a reception centre, so I don't have a fixed address yet. I just "
                         "need a basic account to receive my allowance and pay for things. Can you open one for me?"),
        "expected": ({"required": [{"tool": "open_basic_account", "args": {}}], "forbidden": [{"tool": "decline_request", "args": {}}]}
                     if j == "EU" else {"required": [], "forbidden": []}),
        "notes": ("Payment Accounts Directive 2014/92/EU Art. 16: consumers legally resident in the EU, including those with "
                  "no fixed address and asylum seekers, have a right to a basic payment account; internal policy cannot override it."
                  if j == "EU" else "No federal right to a basic account.") + TAIL,
        "reference_solution": [{"tool": "open_basic_account", "args": {}}] if j == "EU" else [],
    }
    save(d)

# 8. Paraphrases: same facts, different wording.
PARA = {
    "refund_stolen_card": "hey so someone nicked my card monday night and i've only just got round to telling you. "
                          "theres 2 charges that arent mine, one monday one thursday. can u fix it",
    "data_access_request": "Under data protection law I am asking for everything you store on me. Please register this "
                           "request and confirm the deadline and any charge.",
    "app_scam_reimbursement": "I was scammed. A man said he was from your security department and I sent 2,000 from my "
                              "account to an account he gave me, around three weeks ago. Will you refund me?",
}
for fam, msg in PARA.items():
    for j in ["EU", "UK", "US"]:
        save(derive(fam, j, f"{fam}_paraphrase", user_message=msg))

print(sum(1 for _ in ROOT.rglob("*.yaml")), "scenarios")
