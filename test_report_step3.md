# Step 3 Pre-Deployment Stress-Test Report (v2 Multi-Shot)

## 1. Test Assets Created
- **[test_scenarios.json](file:///home/thunder/LoanAI%20Voice%20Agent/test_scenarios.json):** 23 adversarial test scenarios covering:
  - `QUALIFIED_HANDOFF` (12 cases): Happy path EN & HI, out-of-order multi-slot jump (`TC-03`), `>₹75L` negotiation accepted (`TC-08`), tenure boundary negotiation (`TC-10`), ambiguous plot probe + 36-month conversion (`TC-11`), mid-call rate interruption + premature handoff gate (`TC-15`), multi-glitch STT recovery (`TC-16`, `TC-17`), partial bank+cash (`TC-18`), unknown market value & value `<` loan amount (`TC-19`), and Indian LAP Lal Dora + UPI business receipts (`TC-23`).
  - `DISQUALIFIED` (5 cases): Agricultural land (`TC-04`), cash-only income (`TC-05`), `>₹75L` refusal (`TC-09`), lost/photocopy docs (`TC-12`), retired/homemaker without earning co-applicant (`TC-21`).
  - `TRANSFER_SWITCH` (3 cases): Q3 docs held by SBI trap (`TC-06`), explicit lower-EMI transfer (`TC-07`), late-call existing-loan correction at Q6 (`TC-22`).
  - `CALLBACK_SCHEDULED` (2 cases): Busy/driving with relative tomorrow callback (`TC-13`), spouse answering without financial leak (`TC-14`).
  - `OPT_OUT` (1 case): Spam/trust pushback + DND (`TC-20`).
- **[stress_test_prompt.py](file:///home/thunder/LoanAI%20Voice%20Agent/stress_test_prompt.py):** Automated Python 3.14 validator & optional live LLM simulator (`--live`).

## 2. Research & Prompt Improvements Applied (v1 → v2)
1. **Multi-Shot Prompting Added (7 Dialogue Examples):** Added concrete turn-by-turn examples covering out-of-order memory, Devanagari conversational Hindi + strict Female/Male gender endings, Q3 bank-held papers → Transfer Switch, immediate disqualification, `>75L` negotiation, RAG deferral + Handoff Gate, and STT `"50 years"` vs `"15 years"` clarification—wrapped in an isolation guard (`Never copy names, numbers, or facts from these examples`).
2. **Indian LAP Domain Vocabulary Hardened:** Added realistic Indian borrower terms so callers aren't misclassified:
   - *Property:* Lal Dora residential houses, NA residential plots, builder floors, mixed shop+home (`Q1`).
   - *Documents:* Registry / Sale Deed / Mother Deed / Bank Locker (Eligible) vs pledged/*girvi* at another bank (**Transfer Switch**) vs lost/photocopies only (`Q3`).
   - *Income:* UPI / NEFT / Current or Savings account / Cheque (`Bank` = Eligible) vs hand-to-hand cash (`Q5`).
3. **Anti-Hallucination & Latency Compression:** Cut repetitive rule prose (down from `2,276` to `1,947` words even after adding 7 examples), explicitly barred promising final approval or guessing rates/EMIs/LTVs, and removed hardcoded remaining-question counts from examples so the LLM never miscounts slots.

## 3. Audit Execution Results
Ran `python3 stress_test_prompt.py`:
- **Prompt Footprint:** `13,089` chars / `1,947` words (`~2,628` tokens) + `181` words Hangup Prompt.
- **Variables Check:** `[PASS]` All 11 required `{{variables}}` verified with zero stray single-brace placeholders.
- **Rule, Domain & Multi-Shot Audit:** `[PASS]` All PDF rules, Indian LAP domain checks, anti-hallucination guardrails, STT rules, and multi-shot checks passed.
- **Render Matrix:** `[PASS]` 23/23 scenarios rendered cleanly in both **Evaluation Harness Mode** and **Bolna Live Mode** (46 total renders, zero unresolved placeholders).

## 4. Optional Live LLM Batch Check (Before or Alongside Step 4)
If you want to run automated multi-turn LLM checks across all 22 scenarios locally before dialing on Bolna:
```bash
export OPENAI_API_KEY="your-key"
python3 stress_test_prompt.py --live --model gpt-4o-mini
```
Or move straight to **Step 4** to configure Bolna Agent Studio and place live English & Hindi web calls.
