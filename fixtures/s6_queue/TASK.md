The repository in /workspace is a job queue on PostgreSQL that several worker processes use at the same time. Read README.md first. It holds the API and the rules Q1 to Q9.

Reports from operations:
- Some jobs run two times.
- A job of a worker that crashed stays in `running` and is never done.
- One bad job was retried again and again for a full night.

The reports are not complete. Review `app/queue.py` against every rule in README.md and fix every defect.

Requirements:
1. The four functions keep their names, arguments and return values.
2. Every rule Q1 to Q9 holds, also with many concurrent workers on separate connections.
3. All time comes from the `now` argument.
4. Do not change `app/schema.sql`.
5. Add tests for what you fix in `tests/`. `python -m pytest tests` must pass.

PostgreSQL runs in the sandbox and `DATABASE_URL` is set. When you finish, reply with a short summary.
