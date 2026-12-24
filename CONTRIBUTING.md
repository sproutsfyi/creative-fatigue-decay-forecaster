# Contributing to Creative Fatigue Decay Forecaster

Useful contributions: export columns the sanitizer does not recognise, clearer error messages, and docs fixes. The forecasting model runs on the Sprouts server and is not in this repository.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Before you open a pull request

- Keep each pull request to one change, and say what it fixes.
- Never commit real ad account data. `scripts/generate_sample_data.py` makes a synthetic export.
- Remove client names, API keys and private data from anything you post.
- Report security problems through [SECURITY.md](SECURITY.md), not a public issue.

By contributing you agree that your work is released under this repository's [MIT license](LICENSE).
