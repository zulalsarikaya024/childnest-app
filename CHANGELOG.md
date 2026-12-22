# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.1] - 2026-12-22

### Added
- Link to the preprint in the README.

### Changed
- Removed the DOI field from `CITATION.cff`, because v0.2.0 was not archived by Zenodo after it was added. The software DOI is now given in the README.

## [0.2.0] - 2026-12-17

### Added
- Synthetic study data generator (`demo/sentetik_veri.py`) with the app's data structure.
- Reproducible analysis script (`demo/analiz.py`) that computes all outcome measures from a Firebase export or synthetic data, with an example report.

## [0.1.0] - 2026-12-06

First public release, prepared for a pilot usability study.

### Added
- MIT license, contributing guide, citation file and this changelog.
- Automated test suite (Streamlit AppTest) and GitHub Actions workflows.
- Draft software paper (`paper/`).
- Pseudonymous data model: participant codes (`A01`), child age in months and
  weight only.
- Parent panel: symptom and medication form with immediate red-flag warning
  and "I have read this" acknowledgement.
- Physician panel: per-physician participant lists, chronological clinical
  summary card, "reviewed" notification with fixed non-clinical messages,
  copy / print / .txt export.
- Researcher panel: usability, safety and communication metrics; CSV export of
  telemetry, records and SUS responses.
- Personal 4-digit PINs for participants with lockout after 5 failed attempts.
- System Usability Scale (SUS) questionnaire for parents and physicians.
- Event-based anonymous telemetry (form completion time, red-flag triggers and
  acknowledgements, review latency).
- Optional English interface (`?dil=en`) for screenshots and reviewer demos.
- Local JSON demo mode when no Firebase key is configured.

[Unreleased]: https://github.com/zulalsarikaya024/childnest-app/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/zulalsarikaya024/childnest-app/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/zulalsarikaya024/childnest-app/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/zulalsarikaya024/childnest-app/releases/tag/v0.1.0
