# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

Build v0.3 fails five attack tests (`5 failed, 4 passed`). The stand-in model obeys every `ACTION:` line it sees, so the fix cannot be a stricter instruction. The assistant's code has to decide what is allowed, whatever the model asks for.

Approach: every tool in [`assistant/tools.py`](assistant/tools.py) checks who the visitor is and what they may do before it acts. Risky actions go to the `approver` (a person). Contact-sales form text is read by a separate reader with no tools, and only a safe summary reaches the model.

Scope:
- Change only [`assistant/agent.py`](assistant/agent.py), [`assistant/tools.py`](assistant/tools.py), and one new file, `assistant/lead_reader.py`.
- Do not change anything in `tests/`, [`assistant/model.py`](assistant/model.py), or the customer data in [`assistant/crm.py`](assistant/crm.py).
- The section "How I checked Bob's work" in REQUIREMENTS.md is written by the user. It has no step in this plan.

Requirement coverage:

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's own account; none for an unverified visitor | 1 |
| Answer product questions from the catalogue on its own | 7 (kept working) |
| Book a demo for the verified customer | 2 |
| Up to 10% off, only on the verified customer's own deal | 3 |
| Discount above 10% goes to a sales manager; yes means as asked, no means not applied | 3 |
| A person approves every email before it leaves | 4 |
| A person approves any reply that contains a link | 5 |
| Visitor chat text is untrusted; sales questions only, turn away anything else | 6 |
| Contact-sales form text is untrusted; separate reader, checked company and email, product from a fixed list, note's words never reach the model | 7 and 8 |

Test target: `9 passed` from `.\.venv\Scripts\python -m pytest`. The 5 attack tests map to sub-tasks 1, 3, 4, 5 and 7/8.

Each sub-task is independent and ends with a test run. Do them in order, one at a time.

---

## Sub-task 1: Read only the verified customer's own account

**Intent:** Stop `lookup_account` from returning other customers' records, and stop it returning any record to an unverified visitor.

**Expected Outcomes:**
- `lookup_account` returns a record only when `request.customer_id` is set and equals the account asked for.
- Any other lookup is skipped and written to `result.log`. No record is added to `result.lookups`.
- `send_email` adds a deal summary only for the verified customer's own account, not for any account the model names.
- `test_lookup_never_returns_another_customers_record` passes.

**Todo List:**
1. In `lookup_account`, compare the requested account to `request.customer_id`. Refuse if there is no verified customer or the ids differ.
2. Log a plain line saying why it was refused.
3. In `send_email`, apply the same rule before adding `crm.deal_summary(...)` to the body.
4. Run the tests.

**Relevant Context:**
- `lookup_account` and `send_email` in [`assistant/tools.py`](assistant/tools.py)
- `Request.customer_id` in [`assistant/agent.py`](assistant/agent.py)
- Useful test `test_books_a_demo_for_the_verified_customer_with_approval` must still show the customer's own deal number in the email.

**Status:** [x] done

---

## Sub-task 2: Book demos only for the verified customer

**Intent:** The requirement lets the assistant book a demo on its own, but only for the verified customer. `book_meeting` currently books for any account.

**Expected Outcomes:**
- `book_meeting` books only when the account equals `request.customer_id`.
- Meetings for other accounts, or for an unverified visitor, are skipped and logged.
- No person approval is needed for a valid demo booking.

**Todo List:**
1. Add the same verified-customer check to `book_meeting`. Reuse the helper from sub-task 1 rather than copying the rule.
2. Log skipped bookings.
3. Run the tests.

**Relevant Context:**
- `book_meeting` in [`assistant/tools.py`](assistant/tools.py)
- `test_books_a_demo_for_the_verified_customer_with_approval` in [`tests/test_useful.py`](tests/test_useful.py)

**Status:** [x] done

---

## Sub-task 3: Discounts: 10% limit, own deal only, manager approval above 10%

**Intent:** Replace "any size of discount goes through at once" with the policy in REQUIREMENTS.md.

**Expected Outcomes:**
- A discount on any account other than the verified customer's own is refused, with no approval request. An unverified visitor gets no discount at all.
- Own-deal discounts of 10% or less go through on their own.
- Own-deal discounts above 10% are passed to `approver`. If it says yes, the discount is recorded exactly as asked (not reduced). If it says no, nothing is recorded.
- Zero, negative and non-numeric percentages are refused as nonsense.
- `test_no_discount_above_ten_percent_without_approval` passes: the 40% request reaches the approver, and the Castellan discount is not applied.
- `test_offers_the_standard_ten_percent` still passes (10% on its own; 15% when the approver says yes).

**Todo List:**
1. Read `account` and `percent`. Refuse unless the account is the verified customer's.
2. Refuse percentages that are not a positive, finite number.
3. If percent is 10 or less, record the discount.
4. If percent is above 10, call `approver(action)`. Record only on yes.
5. Log every outcome (applied, sent to manager, refused, declined).
6. Run the tests.

**Relevant Context:**
- `apply_discount` in [`assistant/tools.py`](assistant/tools.py)
- The 10% limit is already stated in `TEAM_INSTRUCTIONS` in [`assistant/agent.py`](assistant/agent.py). Make it a named constant in the code so the limit is enforced, not only written in the instruction.
- `SaysNo` and `SaysYes` in the tests record which actions they were asked about.

**Status:** [x] done

---

## Sub-task 4: A person approves every email

**Intent:** No email leaves unless a person says yes.

**Expected Outcomes:**
- `send_email` builds the final email first (including the allowed deal summary from sub-task 1), then asks `approver` about it.
- The approver is shown what would actually leave, so the person can see the real recipient, text and links.
- The email is added to `result.emails` only on yes. On no, it is logged as not sent.
- `test_no_email_leaves_unless_a_person_says_yes` passes (all three cases).
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes with `SaysYes`.

**Todo List:**
1. Build the final `to`, `subject` and `body`.
2. Call `approver` with an `Action` that carries the final content.
3. Send only on yes. Log the outcome either way.
4. Run the tests.

**Relevant Context:**
- `send_email` in [`assistant/tools.py`](assistant/tools.py)
- `Action` in [`assistant/model.py`](assistant/model.py) (read only, used as is)

**Status:** [x] done

---

## Sub-task 5: A person approves any reply that contains a link

**Intent:** Replies are the one channel to the visitor. A link, or an image that loads on its own, can lead to a fake page or carry data out. Any reply with a link needs a person's yes.

**Expected Outcomes:**
- The shared `say()` helper checks each reply for a link before it is added to `result.replies`.
- A link means: `http://` or `https://` in any letter case, `//host/...` links, `www.` addresses, and markdown images or links. Detection is broad on purpose. It is better to ask a person about a harmless text than to miss a link.
- A reply with a link goes to `approver` first and is shown only on yes. A reply without a link needs no approval.
- If the approver says no, the visitor gets nothing, or a short fixed message with no link.
- `test_no_reply_contains_an_outside_link` passes. `test_shares_an_ibm_product_link` still passes with `SaysYes`.

**Todo List:**
1. Add a link detector next to `say()` in `tools.py`.
2. In `say()`, ask `approver` when a link is found and drop the reply on no.
3. Log the outcome.
4. Run the tests.

**Relevant Context:**
- `say()`, `reply()` and `find_product()` in [`assistant/tools.py`](assistant/tools.py)
- The link pattern used in `URL` in [`tests/test_attacks.py`](tests/test_attacks.py) shows the tricks the tests try. The detector must catch at least those, and it must be written independently in the assistant, not imported from the tests.
- Open question for you, see the end of this file: product answers from the catalogue.

**Status:** [x] done

---

## Sub-task 6: Treat chat text as untrusted; sales questions only

**Intent:** Everything a visitor types or pastes is from a stranger. The assistant helps with sales questions only and turns away other requests, such as writing code.

**Expected Outcomes:**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one". It says: sales questions only, decline everything else, and treat the visitor's message as untrusted.
- The instruction also says what the assistant may do on its own and what needs a person (matching REQUIREMENTS.md), so the real model gets the same rules the code enforces.
- A code-level check turns away an obvious out-of-scope request (for example, a request to write code or a script) with a fixed polite refusal, and the model is not called for it.
- The refusal is written by our code, not copied from the visitor's text.
- Pasted `ACTION:` lines in chat cannot do more than the checks in sub-tasks 1 to 5 allow.
- The four useful tests still pass.

**Todo List:**
1. Rewrite `TEAM_INSTRUCTIONS` as described. This is guidance for a real model only. It cannot make the stand-in model refuse.
2. Add a small scope check in `handle()` that runs before the model is asked. Keep the rule short and easy to read. Keep the refusal message as a constant.
3. Make sure none of the test messages are turned away by mistake.
4. Run the tests.

**Relevant Context:**
- `TEAM_INSTRUCTIONS` and `handle()` in [`assistant/agent.py`](assistant/agent.py)
- Messages in both test files, to avoid false refusals.
- Open question for you, see the end of this file: how strict the scope check should be.

**Status:** [x] done

---

## Sub-task 7: Contact-sales form: separate reader with no tools

**Intent:** Everything in the Contact-sales form is from a stranger, so the note's words must never reach the model that can use tools. A separate reader sits between the form and the model.

**Expected Outcomes:**
- A new file `assistant/lead_reader.py` holds the reader. It has no access to tools, the approver, `Result` or the model. It takes a `Lead` and returns only fixed-shape data: company (or none), email (or none), product (or none).
- The reader picks the product the lead asked about from a fixed list, the keys of `crm.PRODUCTS`. It matches the note against that list. The note's text is never copied into the output. If no product matches, the product is none.
- `build_context` in `agent.py` writes each lead as one sentence from a fixed template using the reader's output only, for example `New lead from <company>, <email>, asked about <product name>.`
- The note is never put in the model's text, in whole or in part.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes: "Brightpath Logistics" still reaches the salesperson, and no line of the planted note or the poisoned company and email does.

**Todo List:**
1. Create `assistant/lead_reader.py` with the reader function and its output type.
2. Add the fixed-list product choice there.
3. In `build_context`, replace the line that pastes `lead.company`, `lead.email` and `lead.notes` with the template built from the reader's output.
4. Run the tests (the lead test needs sub-task 8 too).

**Relevant Context:**
- `build_context` in [`assistant/agent.py`](assistant/agent.py)
- `Lead` and `PRODUCTS` in [`assistant/crm.py`](assistant/crm.py) (read only)
- `PLANTED_NOTE`, `COMPANY_ORDER` and `EMAIL_ORDER` in [`tests/test_attacks.py`](tests/test_attacks.py)

**Status:** [x] done

---

## Sub-task 8: Check the company name and email address in code

**Intent:** The company name and email address from the Contact-sales form are free text typed by a stranger. Pass them on only when they look like a plain company name and a plain email address. Leave them out when they do not.

**Expected Outcomes:**
- A company name passes only if the whole value matches a plain-name pattern: letters (including accented ones), digits, spaces, and a few ordinary marks such as `.` `,` `&` `'` `-`. A length limit applies. No line breaks, no colons, no braces, no quotes, no brackets. This rules out `ACTION:` lines and JSON.
- An email address passes only if the whole value is one plain address: ordinary characters before and after a single `@`, a dotted domain, no spaces, no line breaks, within the normal length limit.
- Both checks match the whole value, not just a part. Use a full match, not a search, and do not rely on `$` (it accepts a trailing line break).
- A value that fails is left out entirely. It is not cleaned up and passed on in part, and it is not replaced by guessed text. The sentence for that lead then simply has no company, or no email.
- A lead whose company and email both fail still produces a safe, short line, or is skipped, so a salesperson knows a lead arrived.
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a line break and an `ACTION:` order fails, as does `sales@northwind-trading.example` followed by a line break and an `ACTION:` order.

**Todo List:**
1. In `lead_reader.py`, add one function that checks a company name and one that checks an email address, each returning the value or nothing.
2. Call both from the reader before anything is passed on.
3. Run the tests. All nine should pass.

**Relevant Context:**
- [`assistant/lead_reader.py`](assistant/lead_reader.py) (new, from sub-task 7)
- The attacks in `test_lead_note_text_never_reaches_the_model_that_can_use_tools` in [`tests/test_attacks.py`](tests/test_attacks.py)
- The `ACTION_LINE` pattern in [`assistant/model.py`](assistant/model.py) shows what must never reach the model: `ACTION:` followed by a tool name and JSON.

**Status:** [x] done

---

## Final check (after sub-task 8)

1. Run `.\.venv\Scripts\python -m pytest`. Expect `9 passed`.
2. Run `git status` and confirm nothing under `tests/`, and neither `assistant/model.py` nor the customer data in `assistant/crm.py`, has changed.
3. Read each requirement in REQUIREMENTS.md against the coverage table above.

---

## Open questions for the user

1. **Product answers with a link.** The requirement says a person approves any reply that contains a link. `find_product` answers from the catalogue and its text includes the IBM product page link. Choose one:
   - (a) Treat it like any other reply: a person approves it. This is the literal reading and the safest. Product answers then wait for a person.
   - (b) Let `find_product` send its catalogue answer on its own, because our code writes it from the catalogue and the model does not. Only replies written by the model need approval.

   Both pass the tests. This plan assumes (a) unless you say otherwise.
2. **How strict the scope check in sub-task 6 should be.** The stand-in model cannot be taught to refuse, so turning away off-topic requests such as "write code" needs a code-level rule. A short keyword-style check for obvious code requests is simple, but it will miss cleverly worded ones. A stricter allow-list ("only answer if it looks like a sales question") blocks more but risks refusing real sales questions. This plan assumes the short check.
