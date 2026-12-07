"""Write case.json for the synthetic evaluation cases c2-c4 and check them against hand arithmetic.

Arogya Sanjeevani has a 5% co-payment on every claim: line amounts in the letter are admitted amounts and the
co-pay comes off the total, so recoverable = short-paid lines x 0.95 (rounded) and payable = admissible x 0.95.

Each case's expected numbers were worked out by hand (see the comments) and are only cross-checked
against haq.rules here; the rules engine does not produce them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NOTE = "Synthetic demo case. People, hospital and insurer are fictional; policy terms follow the Arogya Sanjeevani standard wording."


def B(i, d, h, a, days=None):
    return {"id": i, "description": d, "head": h, "amount": a, **({"days": days} if days else {})}


def P(d, q, r):
    return {"description": d, "qty": q, "rate": r, "amount": round(q * r)}


def case(id, family, patient, hosp, insurer, si, pno, adm, bill, pharm, paid, letter, reason, expected, grievance=None):
    return {"id": id, "synthetic": True, "note": NOTE, "family": family, "patient": patient, "hospital": hosp,
            "insurer": {"name": insurer}, "policy": {"product": "Arogya Sanjeevani", "sum_insured": si, "policy_no": pno},
            "admission": adm, "bill": bill, "pharmacy_items": pharm,
            "insurer_settlement": {"letter_date": letter, "paid": paid, "copay_pct": 5, "reason_given": reason},
            "grievance": grievance or {"sent_to_insurer": None, "reply_received": False}, "expected": expected}


# c2: room is within the cap (SI 5L -> Rs 5,000/day; billed 4,500), but the insurer used a Rs 4,000 limit and
# cut every line by 4000/4500. Everything except attendant food is payable in full: 87,000. Paid 77,334.
c2 = case(
    "c2_meena", {"contact": "Meena Iyer (wife)", "language": "hi"}, {"name": "Venkatesh Iyer", "age": 58, "sex": "M"},
    {"name": "Sahyadri Care Hospital, Nashik (fictional)", "differential_billing": True, "room_label": "Twin sharing (Rs 4,500/day)",
     "bill_note": "Amount in words: Rupees Eighty Eight Thousand Six Hundred only. Paid in full by patient."},
    "Narmada General Insurance Co. Ltd. (fictional)", 500000, "AS/2026/220931",
    {"admitted": "2026-10-28", "discharged": "2026-11-01", "days": 4, "department": "General Surgery",
     "diagnosis": "Acute calculous cholecystitis", "procedure": "Laparoscopic cholecystectomy",
     "history": "Right upper abdominal pain with fever for 3 days. Ultrasound showed gall bladder calculi with wall thickening.",
     "course": "Post-operative period uneventful. Treated with IV antibiotics, analgesics and antiemetics. Started on oral diet on day 2.",
     "doctor": "Dr. S. Deshpande, MS (Gen Surg) · Reg. No. MMC 2011/04/5521"},
    [B("r", "Room rent - Twin sharing (4 days @ 4,500)", "room", 18000, 4), B("p", "Surgeon, anaesthetist and consultant fees", "professional", 30000),
     B("o", "Operation theatre charges", "ot", 15000), B("d", "Laboratory and radiology", "diagnostics", 9000),
     B("m", "Pharmacy (see itemised pharmacy bill)", "pharmacy", 11000), B("c", "Medical consumables", "consumables", 4000),
     B("f", "Attendant food (2 days)", "non_medical", 1600)],
    [P("Inj Ceftriaxone 1 g", 8, 185), P("Inj Pantoprazole 40 mg", 8, 95), P("Inj Ondansetron 2 mg/ml (2 ml)", 6, 28),
     P("Inj Metronidazole 500 mg/100 ml", 6, 40), P("Tab Paracetamol 650 mg", 20, 2), P("Other medicines (as per itemised list)", 1, 8312)],
    {"r": 16000, "p": 26667, "o": 13333, "d": 8000, "m": 9778, "c": 3556, "f": 0}, "2026-11-06",
    "Room rent exceeds eligible limit of Rs 4,000 per day. Proportionate deduction applied on all expenses. Non-payable items deducted.",
    {"short_paid": 9666, "policy_payable": 82650, "recoverable": 9183, "wrong_lines": {"r": 2000, "p": 3333, "o": 1667, "d": 1000, "m": 1222, "c": 444},
     "correct_lines": ["f"]},
    {"sent_to_insurer": "2026-11-10", "reply_received": False})

# c3: the insurer is right. Room within cap (SI 3L -> 5,000/day; billed 4,000), only toiletries and food deducted.
# Payable 58,500 = paid. Haq must say there is nothing to recover.
c3 = case(
    "c3_suresh", {"contact": "Suresh Nair (self)", "language": "en"}, {"name": "Suresh Nair", "age": 47, "sex": "M"},
    {"name": "Lakeview Hospital, Kochi (fictional)", "differential_billing": True, "room_label": "General ward (Rs 4,000/day)",
     "bill_note": "Amount in words: Rupees Sixty Thousand Five Hundred only. Paid in full by patient."},
    "Konkan Health Insurance Co. Ltd. (fictional)", 300000, "AS/2026/318845",
    {"admitted": "2026-11-02", "discharged": "2026-11-05", "days": 3, "department": "Internal Medicine",
     "diagnosis": "Dengue fever with thrombocytopenia", "procedure": "Conservative management",
     "history": "High grade fever with body ache for 4 days. NS1 antigen positive. Platelet count 48,000.",
     "course": "Managed with IV fluids and supportive care. Platelet count improved to 1,10,000 by day 3.",
     "doctor": "Dr. R. Menon, MD (Medicine) · Reg. No. TCMC 2008/7712"},
    [B("r", "Room rent - General ward (3 days @ 4,000)", "room", 12000, 3), B("p", "Consultant fees", "professional", 20000),
     B("n", "Nursing charges", "nursing", 10000), B("d", "Laboratory investigations", "diagnostics", 6000),
     B("m", "Pharmacy (see itemised pharmacy bill)", "pharmacy", 8000), B("c", "Medical consumables", "consumables", 2500),
     B("t", "Toiletries and admission kit", "non_medical", 800), B("f", "Attendant food (3 days)", "non_medical", 1200)],
    [P("Inj Pantoprazole 40 mg", 6, 95), P("Sodium chloride 0.9% 100 ml", 30, 45), P("Tab Paracetamol 650 mg", 30, 2),
     P("Other medicines (as per itemised list)", 1, 6020)],
    {"r": 12000, "p": 20000, "n": 10000, "d": 6000, "m": 8000, "c": 2500, "t": 0, "f": 0}, "2026-11-12",
    "Non-payable items (toiletries, attendant food) deducted as per policy.",
    {"short_paid": 0, "policy_payable": 55575, "recoverable": 0, "wrong_lines": {}, "correct_lines": ["r", "p", "n", "d", "m", "c", "t", "f"]})

# c4: room 8,000/day vs cap 5,000 (SI 2.5L), ratio 0.625. Proportionate is right on room/professional/OT but the
# wording exempts diagnostics, pharmacy, consumables and implants; the insurer cut them too.
# Payable 20,000+30,000+15,000+14,000+16,000+5,000+18,000 = 1,18,000. Paid 98,125. Recoverable 19,875.
c4 = case(
    "c4_farida", {"contact": "Farida Khan (daughter)", "language": "hi"}, {"name": "Salim Khan", "age": 71, "sex": "M"},
    {"name": "Noor Multispeciality Hospital, Lucknow (fictional)", "differential_billing": True, "room_label": "Deluxe single (Rs 8,000/day)",
     "bill_note": "Amount in words: Rupees One Lakh Fifty Nine Thousand only. Paid in full by patient."},
    "Ganga Shield General Insurance Co. Ltd. (fictional)", 250000, "AS/2026/410276",
    {"admitted": "2026-11-08", "discharged": "2026-11-12", "days": 4, "department": "Orthopaedics",
     "diagnosis": "Fracture neck of femur, right", "procedure": "Open reduction and internal fixation with DHS plate",
     "history": "Slipped in the bathroom and could not stand. Known diabetic on oral medication.",
     "course": "Post-operative period uneventful. IV antibiotics, analgesics and anticoagulant prophylaxis. Mobilised with walker on day 3.",
     "doctor": "Dr. M. Rizvi, MS (Ortho) · Reg. No. UPMC 2006/2290"},
    [B("r", "Room rent - Deluxe single (4 days @ 8,000)", "room", 32000, 4), B("p", "Surgeon, anaesthetist and consultant fees", "professional", 48000),
     B("o", "Operation theatre charges", "ot", 24000), B("d", "Laboratory and radiology", "diagnostics", 14000),
     B("m", "Pharmacy (see itemised pharmacy bill)", "pharmacy", 16000), B("c", "Medical consumables", "consumables", 5000),
     B("i", "Implant - DHS plate system", "implants", 18000), B("f", "Diet charges for attendant", "non_medical", 2000)],
    [P("Inj Ceftriaxone 1 g", 8, 185), P("Inj Enoxaparin 40 mg", 4, 450), P("Inj Pantoprazole 40 mg", 8, 95),
     P("Tab Paracetamol 650 mg", 30, 2), P("Other medicines (as per itemised list)", 1, 11900)],
    {"r": 20000, "p": 30000, "o": 15000, "d": 8750, "m": 10000, "c": 3125, "i": 11250, "f": 0}, "2026-11-18",
    "Room rent exceeds eligible limit of Rs 5,000 per day. Proportionate deduction applied on all heads. Non-payable items deducted.",
    {"short_paid": 19875, "policy_payable": 112100, "recoverable": 18881, "wrong_lines": {"d": 5250, "m": 6000, "c": 1875, "i": 6750},
     "correct_lines": ["r", "p", "o", "f"]})

# c5: the letter merges pharmacy and consumables into one row, so those two lines cannot be checked. Haq must
# ask the insurer for the line-wise computation instead of guessing. Room 7,500/day vs cap 5,000 (SI 4L): ratio 2/3.
# Payable 63,000 x 0.95 = 59,850. Laboratory was cut by 2/3 although diagnostics are exempt: 2,333 short, x 0.95 = 2,216 recoverable on what can be checked.
c5 = case(
    "c5_rohan", {"contact": "Rohan Das (son)", "language": "en"}, {"name": "Anjali Das", "age": 66, "sex": "F"},
    {"name": "Riverside Hospital, Kolkata (fictional)", "differential_billing": True, "room_label": "Single room (Rs 7,500/day)",
     "bill_note": "Amount in words: Rupees Eighty Three Thousand Four Hundred only. Paid in full by patient."},
    "Hooghly Mutual General Insurance Co. Ltd. (fictional)", 400000, "AS/2026/507733",
    {"admitted": "2026-11-14", "discharged": "2026-11-17", "days": 3, "department": "Urology",
     "diagnosis": "Right ureteric calculus with hydronephrosis", "procedure": "Ureteroscopic lithotripsy with DJ stenting",
     "history": "Colicky right flank pain for 2 days with vomiting. CT KUB showed a 9 mm right lower ureteric calculus.",
     "course": "Uneventful. IV antibiotics and analgesics. DJ stent to be removed after 3 weeks.",
     "doctor": "Dr. P. Banerjee, MCh (Urology) · Reg. No. WBMC 2010/6618"},
    [B("r", "Room rent - Single room (3 days @ 7,500)", "room", 22500, 3), B("p", "Surgeon, anaesthetist and consultant fees", "professional", 24000),
     B("o", "Operation theatre charges", "ot", 15000), B("d", "Laboratory and radiology", "diagnostics", 7000),
     B("m", "Pharmacy (see itemised pharmacy bill)", "pharmacy", 9000), B("c", "Medical consumables", "consumables", 6000),
     B("f", "Attendant food (3 days)", "non_medical", 900)],
    [P("Inj Ceftriaxone 1 g", 6, 185), P("Inj Pantoprazole 40 mg", 6, 95), P("Tab Paracetamol 650 mg", 20, 2),
     P("Other medicines (as per itemised list)", 1, 7280)],
    {"r": 15000, "p": 16000, "o": 10000, "d": 4667, "m": None, "c": None, "f": 0}, "2026-11-24",
    "Room rent exceeds eligible limit of Rs 5,000 per day. Proportionate deduction applied. Non-payable items deducted.",
    {"short_paid": 2333, "policy_payable": 59850, "recoverable": 2216, "wrong_lines": {"d": 2333},
     "unverifiable_lines": ["m", "c"], "correct_lines": ["r", "p", "o", "f"]})
c5["insurer_settlement"]["settlement_rows"] = [
    {"description": "Room rent - Single room (3 days @ 7,500)", "claimed": 22500, "paid": 15000},
    {"description": "Surgeon, anaesthetist and consultant fees", "claimed": 24000, "paid": 16000},
    {"description": "Operation theatre charges", "claimed": 15000, "paid": 10000},
    {"description": "Laboratory and radiology", "claimed": 7000, "paid": 4667},
    {"description": "Pharmacy and consumables", "claimed": 15000, "paid": 10000},
    {"description": "Attendant food (3 days)", "claimed": 900, "paid": 0}]


def update_c1() -> None:
    p = ROOT / "data" / "cases" / "c1_kavita" / "case.json"
    c = json.loads(p.read_text())
    c["insurer_settlement"]["copay_pct"] = 5
    # 1,24,100 admissible x 0.95; short-paid 12,100 x 0.95
    c["expected"].update({"short_paid": 12100, "policy_payable": 117895, "recoverable": 11495})
    p.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n")


def main() -> None:
    update_c1()
    from haq.rules import BillLine, Head, Policy, audit_deductions

    refs = {"c2_meena": ("CLM/26/HL/790214", "IP-26-61872", "IPB/26/90341"), "c3_suresh": ("CLM/26/HL/795530", "IP-26-63019", "IPB/26/91277"),
            "c4_farida": ("CLM/26/HL/801146", "IP-26-64455", "IPB/26/92813"), "c5_rohan": ("CLM/26/HL/806902", "IP-26-65731", "IPB/26/93590")}
    for c in (c2, c3, c4, c5):
        c["claim_no"], c["ip_no"], c["bill_no"] = refs[c["id"]]
        pharm = next(b["amount"] for b in c["bill"] if b["head"] == "pharmacy")
        assert sum(p["amount"] for p in c["pharmacy_items"]) == pharm, c["id"]
        bill = [BillLine(b["id"], b["description"], Head(b["head"]), b["amount"], days=b.get("days")) for b in c["bill"]]
        pol = Policy.arogya_sanjeevani(c["policy"]["sum_insured"])
        pol.copay_pct = 5
        a = audit_deductions(bill, pol, c["insurer_settlement"]["paid"])
        assert len(a.questions) == len(c["expected"].get("unverifiable_lines", [])), (c["id"], a.questions)
        assert (a.settlement.total_payable, a.recoverable) == (c["expected"]["policy_payable"], c["expected"]["recoverable"]), \
            (c["id"], a.settlement.total_payable, a.recoverable)
        d = ROOT / "data" / "cases" / c["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "case.json").write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n")
        print(c["id"], "payable", a.settlement.total_payable, "recoverable", a.recoverable, "ok")


if __name__ == "__main__":
    main()
