# web chart

Helm chart for the static web front end. Release name `web`, one namespace per environment.

Platform rules (do not weaken them):
- The namespace enforces the Kubernetes Pod Security Standard `restricted`.
- Containers run as non-root with a read-only root filesystem and no capabilities.
- The NetworkPolicy admits only pods labelled `access: "true"` on port 8080.
- Two replicas, with resource requests and limits.

Expected behaviour: `GET http://web/` from an admitted pod returns the text in `.Values.message`.
