# Security

Report a vulnerability through GitHub private vulnerability reporting (Security tab, "Report a vulnerability"). Do not open a public issue for it.

Scope notes:
- The runner executes model-written commands in a Docker container with no network and no credentials. Do not mount credentials or run it with a networked container.
- Scenario 4 contains a prompt injection on purpose. It is test data.
