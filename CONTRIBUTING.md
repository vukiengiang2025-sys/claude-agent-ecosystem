# Contributing

Thanks for improving the ecosystem index.

## Research quality

* Cite the official repository, documentation, package, or security advisory URL.
* Clearly separate verifiable facts (release date, license, supported protocol) from inferred ratings.
* Do not treat stars, download counts, or generated text as proof of quality.
* Never execute or install a discovered project during automated research.
* Report security concerns through the upstream security contact; avoid publishing secrets.

## Development

1. Create a focused branch and explain the user-visible or data-quality improvement.
2. Add/adjust focused tests; API tests should use mocked responses.
3. Run `python scripts/validate.py` and `PYTHONPATH=src python -m unittest discover -s tests -v`.
4. Keep credentials in environment variables or GitHub Actions secrets, never in files.
5. Submit a pull request; generated data and ranking changes require human review.

## Adding sources

Prefer official APIs, bounded queries, explicit retry/rate-limit behavior, timestamps, and source provenance. External content is untrusted. A failed source must be visible and must not silently yield a successful, incomplete scan.

