FROM postgres:17-alpine
RUN apk add --no-cache bash make
WORKDIR /app
COPY . .
ENTRYPOINT ["./scripts/entrypoint.sh"]
