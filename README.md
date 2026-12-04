# Education Helpdesk Routing Assistant

A deterministic Python prototype that parses school support tickets, applies explicit category prompts, scores routing confidence, sends clear tickets to the right department, and safely falls back to follow-up questions and human review when the evidence is uncertain.

This is the Project 5 FIP Beginner capstone. It uses only the Python standard library, makes no network calls, and requires no paid API or API key.

## What It Does

- **Ticket parser** - reads one or more tickets from JSON, plain text, or Markdown, validates required fields, and normalizes IDs and aliases.
- **Category prompts** - defines 13 school support categories with a routing prompt, department, weighted phrases, keywords, negative phrases, and follow-up questions.
- **Confidence scoring** - combines category separation and evidence strength into an explainable score from 0 to 1.
- **Confidence-based routing** - auto-routes high-confidence tickets, sends borderline tickets to a human review queue, and sends low-confidence tickets to Helpdesk Triage.
- **Safe fallback** - never guesses a department when classification is uncertain; asks targeted follow-up questions instead.
- **Human review** - a reviewer can resolve an uncertain ticket by selecting a category and recording a note.
- **Manual override** - a reviewer can change any route, with a required reason and a complete before/after record.
- **Audit trail** - writes privacy-safe JSONL events for processing, review, and override actions.
- **Sample data, tests, and demo** - includes 15 clear sample tickets, 4 uncertain tickets, a text-format ticket, 182 automated tests, and a runnable demonstration.

## FIP Requirements

| Requirement | Implementation |
| --- | --- |
| Ticket parser | `src/ticket_parser.py` supports JSON, TXT, and Markdown; validates fields, IDs, body limits, and duplicate IDs. |
| Category prompts | `data/categories.json` contains an explicit prompt, department, signals, and follow-up questions for every category. |
| Confidence-based routing | `src/classifier.py` computes weighted scores, separation, evidence, confidence, and margin. |
| Manual override | `src/pipeline.py` records the previous route, new route, reviewer, reason, and timestamp. |
| Safe fallback | Low-confidence and no-signal tickets go to Helpdesk Triage with follow-up questions, never directly to a department. |
| Follow-up questions | `src/followups.py` builds comparison, category-specific, and generic questions. |
| Human review | `queue` and `review` commands manage pending uncertain tickets. |
| Sample data | `data/tickets/` contains clear, uncertain, and text-format examples. |
| Tests | 182 tests cover parsing, scoring, routing, fallback, review, override, storage, CLI, and demo. |
| Demo | `python demo.py` runs the complete flow and writes `outputs/demo_transcript.md`. |
| README | This document explains setup, design, decisions, privacy, and limitations. |

## Live demo

**Triage Desk:** https://fip-triage-desk.vercel.app

The deployment is a static Vite build plus one Vercel Python function. Vercel functions use ephemeral `/tmp` storage, so tickets, reviews and audit events on the live site may reset when a function instance recycles. Use the local browser server for persistent data.

## Browser application (Triage Desk)

The React client covers routing, the human review queue, ticket evidence, review and override forms, and the audit event log.

```bash
cd frontend
npm install
npm run build
cd ..
python helpdesk.py serve-ui
```

Open `http://127.0.0.1:8000`. For frontend development, run the API in one terminal and `npm run dev` in `frontend/` (port 5176).

## Quick Start

Requires Python 3.10 or newer. The project was verified with Python 3.15.2.

```bash
# From the project folder
python -m unittest discover -s tests -v
python demo.py
```

The demo writes `outputs/demo_transcript.md` and prints the same transcript. It uses a temporary runtime directory, so it does not create files under `var/`.

Route the sample tickets:

```bash
python helpdesk.py route data/tickets/sample_tickets.json
python helpdesk.py route data/tickets/uncertain_tickets.json
```

Or use the module entry point:

```bash
python -m src route data/tickets/sample_tickets.json
```

## Demo

```bash
python demo.py
```

The demo covers:

1. Category prompts and department routing.
2. Parsing a text-format ticket.
3. Auto-routing 15 clear tickets across the category set.
4. Safely handling ambiguous and no-signal tickets with follow-up questions.
5. Showing the human review queue and resolving a ticket.
6. Manually overriding a technology route to Facilities with a recorded reason.
7. Reading the audit log and confirming that raw ticket text is not stored there.

Captured output: [`outputs/demo_transcript.md`](outputs/demo_transcript.md).

## Ticket Input

### JSON

A JSON file can contain one ticket object, a list of ticket objects, or an object with a `tickets` list.

```json
[
  {
    "ticket_id": "TKT-1001",
    "subject": "School Chromebook will not connect to Wi-Fi",
    "body": "My daughter's school Chromebook will not connect to the school Wi-Fi since this morning.",
    "requester_name": "Amina Yusuf",
    "requester_role": "parent",
    "school": "Cedar Grove Elementary",
    "urgency": "high",
    "channel": "email",
    "submitted_at": "2026-11-20T08:15:00Z"
  }
]
```

Required fields are `subject` and `body`. `ticket_id` is optional; when omitted, a stable ID is generated from the subject and body. IDs are normalized to uppercase and must be 2-64 characters using letters, digits, hyphens, or underscores.

Accepted roles: `student`, `parent`, `guardian`, `teacher`, `staff`, `administrator`, `other`. Accepted channels: `email`, `phone`, `walk_in`, `portal`, `other`. Accepted urgency values: `low`, `normal`, `high`, `urgent`. Common aliases such as `Parent/Guardian`, `Walk-in`, `Web`, and `Critical` are normalized.

### Text and Markdown

A text ticket can use a header block followed by `---` and the body:

```text
Ticket ID: TKT-3001
Subject: School bus route question
Requester: Amina Yusuf
Role: parent
School: Cedar Grove Elementary
Urgency: normal
Channel: email
---
Our school bus route changed this week and the bus stop is now farther from our home.
```

A plain text file without headers is also accepted. The first sentence becomes the subject, and the whole text becomes the body. `.md` files use the same parser.

## Categories and Departments

| Category ID | Category | Department |
| --- | --- | --- |
| `enrollment` | Enrollment and Registration | Registrar's Office |
| `attendance` | Attendance and Absences | Attendance Office |
| `academic` | Academic Support and Tutoring | Academic Support Center |
| `counseling` | Counseling and Student Wellbeing | School Counseling Office |
| `special_education` | Special Education and Accessibility | Special Education Department |
| `technology` | Technology and Devices | IT Helpdesk |
| `facilities` | Facilities and Maintenance | Facilities Department |
| `transportation` | Transportation and Buses | Transportation Office |
| `health` | Health and Medical | School Health Office |
| `safety` | Safety and Security | School Safety Team |
| `finance` | Fees and Payments | Business Office |
| `food` | Food and Nutrition | Nutrition Services |
| `activities` | Activities and Events | Student Activities Office |

The fallback department is **Helpdesk Triage**. The review queue department is **Helpdesk Review Queue**.

Every category has:

- A natural-language **category prompt** explaining what belongs there.
- A **department** that receives auto-routed tickets.
- **Phrases** worth 4 points each.
- **Keywords** worth 2 points each.
- Optional **negative phrases** that subtract 3 points.
- **Follow-up questions** used when the ticket is uncertain.

The category prompt is documentation and a human-readable decision aid, not an LLM prompt. Classification is performed entirely by deterministic lexical matching.

## Confidence Scoring

Tickets are normalized with Unicode normalization, case folding, and punctuation removal. Matching uses whole normalized phrases, so `bus` does not match `business`, but `Wi-Fi` matches `wi fi`.

For each category:

```text
score = max(0, sum of matched phrase, keyword, and negative weights)
```

Then the top category is converted into a confidence score:

```text
separation = top_score / total_positive_score
evidence   = min(1, top_score / evidence_scale)
confidence = 0.7 * separation + 0.3 * evidence
margin     = (top_score - second_score) / top_score
```

The default thresholds are:

| Setting | Value | Meaning |
| --- | --- | --- |
| `auto_route_threshold` | 0.82 | Minimum confidence for automatic routing. |
| `review_threshold` | 0.60 | Minimum confidence for human review rather than follow-up fallback. |
| `minimum_margin` | 0.25 | Minimum separation from the runner-up for automatic routing. |
| `evidence_scale` | 6.0 | Score at which evidence is considered complete. |
| `max_followups` | 3 | Maximum follow-up questions shown. |

Decision rules:

| Condition | Decision | Destination |
| --- | --- | --- |
| No category signals | `needs_followup` | Helpdesk Triage |
| Confidence >= 0.82 and margin >= 0.25 | `auto_route` | Category department |
| Confidence >= 0.60 | `needs_review` | Helpdesk Review Queue |
| Confidence < 0.60 | `needs_followup` | Helpdesk Triage |

Each saved record includes every category score, matched signals with weights, separation, evidence, confidence, margin, thresholds, the formula, and a plain-language explanation. This makes a routing decision auditable rather than a black box.

### Worked Examples

- **Clear technology ticket:** “school Chromebook” and “chromebook will not” are strong phrases, with supporting keywords. Confidence reaches 1.000 and the ticket routes to IT Helpdesk.
- **Single weak signal:** one keyword such as “registration” produces confidence 0.800. That is below the auto-route threshold, so the ticket goes to human review instead of being guessed.
- **Tie:** “reading” (Academic) and “IEP” (Special Education) both score 2. The confidence is 0.450 and the ticket falls back to Helpdesk Triage with a comparison question.
- **Overlapping categories:** an attendance letter plus a change of address produces confidence 0.720 with a margin of 0.333. The top suggestion is Attendance, but confidence is below the 0.82 auto-route threshold, so a reviewer decides.

## Follow-Up Questions

Uncertain tickets receive up to three questions. The generator chooses from:

1. A comparison question when two categories are close: “Is this request mainly about X or Y?”
2. Category-specific questions from `data/categories.json`.
3. Generic fallback questions when no category matched:
   - What is the main issue or request?
   - Is this urgent or a safety concern?
   - Who is affected?
   - Which school or office is involved?

Questions are deduplicated and capped by `max_followups`.

## Human Review and Manual Override

### Review an uncertain ticket

```bash
python helpdesk.py queue
python helpdesk.py review TKT-2003 --category attendance --reviewer "Ms. Rivera" --note "Confirmed attendance letter."
```

Review is only allowed for tickets with a pending review. It records the reviewer, note, resolved timestamp, and a history entry.

Both `needs_review` and `needs_followup` tickets require human attention and appear in the queue. A `needs_followup` ticket remains routed to Helpdesk Triage until a reviewer resolves it; a `needs_review` ticket is routed to Helpdesk Review Queue.

### Override a route

```bash
python helpdesk.py override TKT-1014 --category facilities --reviewer "Facilities Lead" --reason "The projector installation is a room repair."
```

Override is allowed for any saved ticket. It requires a reviewer and a reason of at least 3 characters, preserves the previous route, records the new route, and flags the ticket as `overridden`. If the ticket was pending review, the override resolves the review.

## Command Reference

| Command | Purpose |
| --- | --- |
| `python helpdesk.py categories` | Show category prompts, departments, and signal counts. |
| `python helpdesk.py parse FILE` | Parse and validate a ticket file without routing. |
| `python helpdesk.py route FILE` | Parse, classify, save, and log tickets. |
| `python helpdesk.py route FILE --replace` | Replace existing tickets with the same IDs. |
| `python helpdesk.py show TICKET_ID` | Show a saved ticket and its classification details. |
| `python helpdesk.py queue` | List tickets waiting for human review, highest priority first. |
| `python helpdesk.py review TICKET_ID --category ID --reviewer NAME` | Resolve an uncertain ticket. |
| `python helpdesk.py override TICKET_ID --category ID --reviewer NAME --reason TEXT` | Change a route with an audit record. |
| `python helpdesk.py events --limit 20` | Show recent privacy-safe audit events. |

All commands accept `--config PATH`, `--root PATH`, and `--json`. The default runtime directory is `var/`, which is ignored by Git.

## Sample Data

| File | Purpose |
| --- | --- |
| `data/tickets/sample_tickets.json` | 15 clear tickets covering all 13 categories; technology and safety each appear twice, including a safety escalation and a manual-override example. |
| `data/tickets/uncertain_tickets.json` | 4 uncertain tickets: two follow-up cases and two human-review cases. |
| `data/tickets/sample_ticket.txt` | Text-format ticket for parser demonstration. |
| `data/categories.json` | Category prompts, departments, weighted signals, negative phrases, and follow-up questions. |

## Project Structure

```text
05-Education-Helpdesk-Routing-Assistant/
├── .gitignore
├── config.json
├── data/
│   ├── categories.json
│   └── tickets/
│       ├── sample_tickets.json
│       ├── uncertain_tickets.json
│       └── sample_ticket.txt
├── outputs/
│   └── demo_transcript.md
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── categories.py
│   ├── classifier.py
│   ├── cli.py
│   ├── config.py
│   ├── errors.py
│   ├── followups.py
│   ├── pipeline.py
│   ├── routing.py
│   ├── storage.py
│   ├── text_processing.py
│   ├── ticket_parser.py
│   └── time_utils.py
├── tests/
│   ├── __init__.py
│   ├── helpers.py
│   ├── test_categories.py
│   ├── test_classifier.py
│   ├── test_cli.py
│   ├── test_config.py
│   ├── test_demo.py
│   ├── test_followups.py
│   ├── test_pipeline.py
│   ├── test_routing.py
│   ├── test_storage.py
│   ├── test_text_processing.py
│   └── test_ticket_parser.py
├── demo.py
├── helpdesk.py
├── requirements.txt
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite covers:

- Configuration and category-catalog validation.
- JSON, text, and Markdown ticket parsing, aliases, limits, invalid UTF-8, and invalid input.
- Weighted scoring, confidence values, margins, negative signals, and tie handling.
- Auto-route, review, and follow-up decisions.
- Follow-up question generation and limits.
- Route priority and fallback departments.
- Record storage, overwrite protection, path-traversal protection, and top-level and nested event-log redaction.
- Human review and manual override flows.
- CLI success and error paths.
- Demo determinism and required content.

Current result: **182 tests passed**.

## Design Decisions

- **Deterministic instead of model-based.** A rule-based classifier is easy to run offline, audit, and test. Every decision can be traced to matched phrases and weights.
- **Category prompts are explicit.** Each category has a prompt that explains its scope, which makes the catalog reviewable by school staff without reading code.
- **Conservative routing.** A high score is not enough if the runner-up is close. The margin rule prevents a coin-flip route.
- **Fallback before guessing.** Low-confidence tickets are not sent to a department. They go to Helpdesk Triage and receive follow-up questions.
- **Human review is a first-class state.** Review is not a comment on an auto-route; it is a separate resolution path for uncertain tickets.
- **Override is auditable.** A manual override must include a reason and preserves the previous route, reviewer, and timestamp.
- **Privacy-safe audit logs.** Event records include IDs, decisions, departments, confidence, and action metadata, but not ticket bodies, subjects, notes, reasons, or questions.
- **Tickets are snapshots.** Saved records keep the parsed ticket, scores, explanation, follow-ups, route, review state, override, and history together.

## Limitations

- **Lexical, not semantic.** The classifier depends on configured phrases and keywords. It does not understand negation, sarcasm, multilingual text, or novel vocabulary outside the catalog.
- **English-oriented normalization.** Accented and non-Latin text is preserved in storage but may not match English phrases.
- **No machine learning.** The confidence score is a deterministic heuristic, not a calibrated probability.
- **Urgency is not inferred.** A safety category raises priority, but semantic urgency detection from free text is not implemented.
- **Category overlap is expected.** The catalog intentionally routes overlapping cases to review rather than forcing a choice.
- **No external integrations.** There is no email, SIS, ticketing-system, authentication, or database integration.
- **Local single-process storage.** Records and events are JSON/JSONL files. There is no locking or multi-user concurrency control.
- **Not a substitute for school policy.** Departments, categories, thresholds, and review rules must be adapted to the school's actual procedures.
- **Follow-up answers are not automatically reclassified.** A reviewer records the resolution; the prototype does not run a second classification pass on a follow-up conversation.

## Privacy and Repository Hygiene

- No secrets, API keys, or paid services are required.
- No network requests, subprocesses, dynamic evaluation, or third-party packages are used.
- `var/` runtime tickets and logs are ignored by Git.
- `.env`, virtual environments, caches, coverage output, logs, and private key files are ignored.
- Ticket IDs are validated before being used in file paths.
- Record writes use a temporary file and atomic replace.
- Event logs deliberately omit free-text ticket content.
- The demo uses a temporary directory and does not write into `var/`.

## Configuration

The main settings are in `config.json`:

- Input limits and allowed file extensions.
- Phrase, keyword, and negative weights.
- Confidence thresholds and evidence scale.
- Maximum follow-up questions.
- Review queue department.
- Runtime ticket and event-log paths.

Category content is maintained separately in `data/categories.json` so routing policy can be reviewed and changed without editing Python code.
