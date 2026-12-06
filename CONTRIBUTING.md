# Contributing to ChildNest

Thank you for your interest in ChildNest. This is a small research prototype
maintained by a single author, so please keep expectations modest: issues are
usually answered within two weeks.

## Reporting a problem or asking for help

Open an issue at <https://github.com/zulalsarikaya024/childnest-app/issues>.
Please include:

- what you did (which panel: parent, physician or researcher),
- what you expected and what happened instead,
- your Python and Streamlit versions if you run the app locally.

**Never post real participant data, PINs, passwords or Firebase keys in an
issue.** Use test codes starting with `Z` (for example `Z01`) in examples.

## Proposing a change

1. Fork the repository and create a branch.
2. Install the development requirements:

   ```bash
   pip install -r requirements.txt -r requirements-dev.txt
   ```

3. Make your change and run the tests:

   ```bash
   pytest
   ```

4. Open a pull request describing what changed and why.

The test suite runs the whole app in local demo mode (no Firebase needed) and
also runs automatically on every pull request.

## Ground rules

- ChildNest is **not a clinical tool**. Changes must not add diagnosis or
  treatment recommendations.
- Do not add fields that collect directly identifying data (names, national ID
  numbers, dates of birth, phone numbers).
- While a pilot study is running, the participant-facing interface is frozen so
  that all participants see the same screens. Changes to the parent or
  physician screens are merged only between studies.
- The red-flag thresholds (`ATES_ESIGI`, `BEBEK_ATES_ESIGI`,
  `KRITIK_SEMPTOMLAR` in `app.py`) are study parameters. Changing them needs a
  clinical justification in the pull request.
