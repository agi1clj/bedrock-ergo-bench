# Contributing

Issues and pull requests are welcome.

1. Open an issue first for a new scenario or a change to the runner. Small fixes can go straight to a pull request.
2. Run `python bench/run.py verify` before you push. Every broken fixture must fail and every reference fix must pass.
3. Keep fixtures synthetic. Do not add customer data, real logs, account IDs or credentials.
4. Do not edit files in `results/`. They are the record of one experiment. Put a new experiment in a new directory.
5. Use conventional commit messages (`feat:`, `fix:`, `docs:`).

A new model needs one entry in `models.json` with its pinned Bedrock model ID and its prices with a source and a date.
