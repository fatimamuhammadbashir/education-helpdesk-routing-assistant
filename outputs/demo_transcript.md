Education Helpdesk Routing Assistant - Demo
===================================================
Deterministic category prompts, confidence routing and human review.

1. Category prompts and departments
---------------------------------------------------
Enrollment and Registration -> Registrar's Office
  Prompt: Route requests about enrolling a student, registration, transfers, transcripts, student records, proof of residency, or registration deadlines.
Attendance and Absences -> Attendance Office
  Prompt: Route requests about absences, tardies, attendance letters, absence notes, early dismissal, or attendance records.
Academic Support and Tutoring -> Academic Support Center
  Prompt: Route requests about tutoring, homework help, reading or math support, study skills, credit recovery, summer school, or grade improvement.
Counseling and Student Wellbeing -> School Counseling Office
  Prompt: Route requests about counseling, anxiety, depression, bullying, peer conflict, grief, family crisis, or social and emotional support.
... plus 9 more categories and the Helpdesk Triage fallback.

2. Parse a text ticket
---------------------------------------------------
Parsed TKT-3001: School bus route question (Cedar Grove Elementary)

3. Route clear tickets
---------------------------------------------------
Processed 15 clear tickets: auto_route=15; needs_review=0; needs_followup=0
TKT-1001: Technology and Devices -> IT Helpdesk (confidence 1.000)
TKT-1004: Special Education and Accessibility -> Special Education Department (confidence 0.942)
TKT-1005: Transportation and Buses -> Transportation Office (confidence 1.000)
TKT-1014: Technology and Devices -> IT Helpdesk (confidence 1.000)

4. Safe fallback for uncertain tickets
---------------------------------------------------
Processed 4 uncertain tickets: auto_route=0; needs_review=2; needs_followup=2
TKT-2001: needs_followup (confidence 0.450) -> Helpdesk Triage
  The best match, Academic Support and Tutoring, has confidence 0.450, below the review threshold 0.60. Ask follow-up questions before routing.
  Follow-up: Is this request mainly about Academic Support and Tutoring or Special Education and Accessibility?
  Follow-up: Which subject and grade level need support?
  Follow-up: Is this a request for ongoing tutoring or a one-time question?
TKT-2002: needs_followup (confidence 0.000) -> Helpdesk Triage
  No category-specific signals were found, so the ticket falls back to Helpdesk Triage with follow-up questions.
  Follow-up: What is the main issue or request?
  Follow-up: Is this urgent or a safety concern?
  Follow-up: Who is affected: a student, family member, staff member, or school facility?
TKT-2003: needs_review (confidence 0.720) -> Helpdesk Review Queue
  Attendance and Absences is the best match at confidence 0.720, but automatic routing requires confidence >= 0.82 and margin >= 0.25. The next best category is Enrollment and Registration.
  Follow-up: Is this request mainly about Attendance and Absences or Enrollment and Registration?
  Follow-up: What date or dates does the absence or attendance issue concern?
  Follow-up: Has an absence note already been submitted?

5. Human review queue
---------------------------------------------------
Queue before review: 4 pending
  TKT-2001 [normal] suggested: Academic Support Center
  TKT-2002 [normal] suggested: none
  TKT-2003 [normal] suggested: Attendance Office
  TKT-2004 [normal] suggested: Nutrition Services
Resolved TKT-2003 -> Attendance Office (reviewed)
Queue after review: 3 pending

6. Manual override
---------------------------------------------------
TKT-1014 previous route: IT Helpdesk
TKT-1014 new route: Facilities Department (overridden)
Reason recorded: The projector installation is a room repair, not an account issue.

7. Privacy-safe audit trail
---------------------------------------------------
Events recorded: 21
  ticket_processed | TKT-2001
  ticket_processed | TKT-2002
  ticket_processed | TKT-2003
  ticket_processed | TKT-2004
  ticket_reviewed | TKT-2003
  ticket_overridden | TKT-1014
Raw ticket body present in event log: no

Demo complete: clear routes, follow-up fallback, review and override.
All runtime files were written to a temporary directory.
