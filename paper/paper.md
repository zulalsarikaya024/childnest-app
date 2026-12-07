---
title: 'ChildNest: a research platform for studying parent–physician communication in remote paediatric symptom reporting'
tags:
  - Python
  - Streamlit
  - paediatrics
  - telemedicine
  - usability
  - System Usability Scale
authors:
  - name: Ayşe Zülal Sarıkaya
    orcid: 0009-0005-0708-9970
    affiliation: 1
affiliations:
  - name: Independent Researcher, Türkiye
    index: 1
date: 6 December 2026
bibliography: paper.bib
---

# Summary

ChildNest is an open-source web application for running small usability and
communication studies in which parents report their child's symptoms and
medications at home and physicians review those reports remotely. It provides
three role-specific panels in one Streamlit [@streamlit] application. Parents
log in with a study code and a personal PIN, record fever, symptoms and
medication doses, and are shown an immediate red-flag warning when predefined
danger signs are entered. Physicians see only the participants assigned to
them, read a chronological summary card, and mark records as reviewed; the
parent then sees that the report has been reviewed. Researchers get live
usability, safety and communication metrics and can export all data as CSV.

The platform is built for research rather than care. It stores no directly
identifying information (only a pseudonymous code, the child's age in months
and weight), it never gives diagnostic or treatment advice, and every
interaction relevant to the study is logged as an anonymous telemetry event.
A System Usability Scale (SUS) questionnaire [@brooke1996; @lewis2018] is built
in for both parents and physicians.

# Statement of need

Remote symptom reporting by parents is a promising way to support paediatric
care between visits, but the questions that decide whether such tools help are
largely about human factors: can a parent complete a report quickly on a
phone, do they notice and act on safety warnings, and does the physician
actually read and respond to what was sent? Answering these questions needs a
working system that real parents and physicians can use, together with
fine-grained, timestamped measurements of how they use it.

General-purpose electronic data capture systems such as REDCap [@harris2009]
and mobile survey tools such as Open Data Kit [@hartung2010] are excellent for
collecting questionnaires, but they are not designed to model a two-sided
interaction in which a physician reviews a parent's entries and the parent
sees the outcome. Commercial telemedicine products, on the other hand, are
closed, collect identifying data, and do not expose the interaction-level
measurements a usability study needs. Researchers who want to study
parent–physician communication therefore often have to build a bespoke
prototype for each study, which is costly and hard to reproduce.

ChildNest fills this gap for small pilot studies (tens of families and a
handful of physicians). It is aimed at clinician-researchers, nursing and
public-health researchers, and human–computer interaction researchers who
need a ready, privacy-preserving instrument that can be deployed for free and
adapted by editing a few constants.

# State of the field

<!-- TODO: add 3–5 peer-reviewed references on paediatric remote symptom
reporting / parent-reported outcomes and on usability evaluation of mHealth
tools, and position ChildNest against them. Do not cite papers you have not
read. -->

Existing open-source research tools cover parts of this workflow. REDCap
[@harris2009] and Open Data Kit [@hartung2010] support structured data
collection with audit trails, and SUS is the most widely used standardised
usability questionnaire, with well-described scoring and interpretation
[@brooke1996; @bangor2008; @lewis2018]. To our knowledge, no open-source tool
combines (i) parent-side symptom and medication entry with immediate
rule-based safety warnings, (ii) a physician review loop with feedback to the
parent, and (iii) built-in measurement of completion time, warning
acknowledgement and review latency, in a form that can be deployed without
institutional infrastructure.

# Software design

ChildNest is a single Python module (`app.py`) built on Streamlit
[@streamlit], with pandas [@mckinney2010] for data handling and Plotly
[@plotly] for charts. This keeps the whole study instrument readable in one
file, which matters for ethics review: committee members and co-investigators
can see exactly what is collected.

**Storage.** A small storage interface (`ekle`, `yaz`, `oku`: append, write,
read) has two implementations. In production it uses the Firebase Realtime
Database through the server-side Admin SDK, so the database can stay fully
locked to browsers. Without a key it falls back to a local JSON file, which
makes local demos and the automated test suite possible without any external
service.

**Data model.** Data are stored under five paths: participant profiles,
symptom records, physician reviews, SUS responses and telemetry events. Codes
starting with `Z` are reserved for testing and are excluded from all metrics
and exports by default, so the same deployment can be demonstrated without
contaminating study data.

**Safety rules.** Red-flag rules are plain constants (a fever threshold, a
lower threshold for infants under three months, and a list of emergency
symptoms). The warning appears as soon as a field changes, before saving, and
the parent's acknowledgement is timed.

**Measurement.** Each study-relevant action is written as an event with a
random session identifier: login, failed login, red-flag shown and
acknowledged, form completed (with time from first interaction and from form
opening), summary viewed, record reviewed (with latency from entry), review
seen by the parent, and SUS completed. The researcher panel computes summary
metrics from these events and exports them as CSV for analysis.

**Access control.** Parents use a personal PIN with lockout after repeated
failures; physicians have individual passwords and see only their assigned
participants; the researcher panel has its own password. All secrets are kept
in Streamlit's secrets store, never in links.

**Language.** Participants see a Turkish interface. Adding `?dil=en` to a link
shows the parent and physician screens in English for reviewers, while values
written to the database stay in Turkish so that data from both interfaces can
be analysed together.

A synthetic data generator and an analysis script (`demo/`) share the
application's data model; the analysis reads a Firebase JSON export directly,
so the outcome tables in a study report can be regenerated with one command.

The test suite runs the complete application with Streamlit's AppTest in local
mode and covers login and lockout, red-flag thresholds, record storage,
physician visibility and review, SUS scoring, researcher metrics and PIN
generation. It runs on every change through GitHub Actions.

# Research impact statement

<!-- TODO: update after the pilot. JOSS requires evidence of actual research
use, not planned use. Replace this section with what happened: number of
participants, period, ethics approval reference, and any resulting
presentation, preprint or paper. -->

ChildNest was developed for a planned pilot study of usability and
parent–physician communication with 25–30 parents and 5–10 physicians in
Türkiye. To make the measurement pipeline reproducible before any participant
data exist, the repository includes a synthetic data generator that produces a
complete study (30 parents, 8 physicians, 8 weeks) in the app's own data
format, and an analysis script that computes every outcome measure (form
completion time, share of forms completed within two minutes, red-flag
acknowledgement rate and time, physician review coverage and latency, and SUS
scores for both groups) from either that synthetic data or a real database
export. The same script will be used unchanged on the pilot data, so other
groups can reproduce the analysis or reuse the platform and analysis for their
own studies.

# AI usage disclosure

Generative AI was used substantially in this project. Claude Code (Anthropic;
model Claude Opus 5.5) was used between November and December 2026 to write
most of the application code, the automated tests, the documentation and a
first draft of this paper, following the author's specifications and
feedback. The author defined the study design and requirements, reviewed and
tested all generated code in the running application, made the design
decisions described above, and revised and approved the final text. The
author takes full responsibility for the software and this paper.

# Acknowledgements

<!-- TODO: physicians, ethics committee, or others who helped. -->

# References
