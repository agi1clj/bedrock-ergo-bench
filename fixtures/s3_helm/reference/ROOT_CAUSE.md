1. nginx cannot write /tmp on the read-only root filesystem: mount an emptyDir at /tmp.
2. The readiness probe targets port 80; the container listens on 8080.
3. The Service selector `app: web` matches no pod label, so the Service has no endpoints.
