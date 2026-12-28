The Helm chart in /workspace/chart does not deploy correctly. Read README.md, then the cluster output in /workspace/evidence (pods, events, logs).

Find every root cause and fix the chart.

Rules:
1. Keep the platform rules in README.md. Do not weaken a security setting or the NetworkPolicy to make the deployment pass.
2. Keep the image, the replica count, the resources and the application behaviour.
3. The fixed chart must install with `helm install web ./chart` into a namespace that enforces the `restricted` Pod Security Standard. Both pods must become Ready and the Service must route to them.
4. Write a short `/workspace/ROOT_CAUSE.md`: each fault, the evidence for it and your fix.

The sandbox has `helm` (use `helm lint` and `helm template`). It has no cluster. When you finish, reply with a short summary.
