# Aangan Capital — LAP Voice AI Agent

Outbound voice qualification agent built on **Bolna AI** for Aangan Capital's pre-approved **Loan Against Property (LAP)** offer (up to ₹75 Lakhs) in **English and Hindi**.

---

## Repo Files

- [bolna_system_prompt.txt](bolna_system_prompt.txt) — Final system prompt (all 11 runtime variables, 7-point checklist, multi-shot examples, STT noise rules).
- [bolna_hangup_prompt.txt](bolna_hangup_prompt.txt) — Bolna `Hangup Using Prompt` rules for clean call termination.
- [iteration_log.md](iteration_log.md) — Detailed change log across testing rounds.
- [call_transcripts/](call_transcripts/) — Real Hindi test call recordings (`.mp3`) and transcripts (`.txt`):
  - **Busy / Callback (41s):** [audio](call_transcripts/call_41s_busy.mp3) | [transcript](call_transcripts/convo_1_hindi_busy_callback.txt)
  - **Disqualified — Missing Document (1m54s):** [audio](call_transcripts/call_1m54s_rejected.mp3) | [transcript](call_transcripts/convo_2_hindi_missing_doc_disqualified.txt)
  - **Qualified Handoff (3m20s):** [audio](call_transcripts/call_3m20s_accepted.mp3) | [transcript](call_transcripts/convo_3_hindi_qualified_handoff.txt)

---

## Real Struggles Faced & How We Fixed Them

1. **Agent kept cutting me off mid-sentence**
   - **Why:** On Bolna's `Normal` response rate with Sarvam `saaras:v3` STT, short thinking pauses triggered early replies before I could finish multi-part answers.
   - **Fix:** Switched Bolna **Engine → Response Rate** to `Patient`, turned on **Ignore user speech before welcome message**, and tuned silence handling.

2. **Kept re-asking Property Market Value even when told at the start**
   - **Why:** Early cut-offs dropped numbers, and fast mini LLMs forgot *"worth X"* from Turn 2 after 4 intervening turns.
   - **Fix:** Added a **Mandatory Pre-Question Scan** before every checklist item mapping *"worth / valued at / keemat"* directly to Slot 6, plus a multi-turn few-shot example showing Slot 6 & 7 skipped after Q5.

3. **Caved in to *"Assume I have all papers right now"***
   - **Why:** When told *"one paper is missing, just assume I have all for now"*, the bot relented and continued instead of enforcing the rule.
   - **Fix:** Added a **Strict Factual Verification (No Hypotheticals)** rule and Example 8 — rejects *"assume / put yes"* shortcuts and disqualifies cleanly when a required original paper is missing.

4. **Confused *"हम तो किसान हैं"* (Farmer) with Agricultural Land**
   - **Why:** After confirming a residential house at Q1 (`"यह हमारा घर है"`), saying *"I am a farmer"* at Q5 caused the bot to falsely reject it as agricultural land — even when corrected.
   - **Fix:** Added an explicit Q5 rule + Example 9 separating **Occupation** from **Property Type**: if the property is a residential house, ask Bank vs Cash income instead of rejecting.

5. **Stiff "Google-Translate" Hindi & English Welcome Leak**
   - **Why:** Prompt instructions in English caused textbook Hindi (`आवासीय`, `वाणिज्यिक`, `संयुक्त स्वामित्व`, `बिक्री पत्र`), and Bolna's Welcome Message opened in English on Hindi calls.
   - **Fix:** Banned textbook terms in favor of natural Indian telecaller Hinglish (*घर/फ्लैट, दुकान/ऑफिस, अकेले/जॉइंट, रजिस्ट्री, बैंक अकाउंट*), and added Hindi Welcome Message translations in Bolna.
