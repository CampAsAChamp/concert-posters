FROM python:3.12-slim

LABEL org.opencontainers.image.source=https://github.com/CampAsAChamp/concert-posters

# Optional Zscaler (or similar) CA for apt/pip on corporate networks (gitignored).
COPY docker/certs/ /tmp/certs/
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
         ca-certificates ffmpeg fontconfig fonts-roboto-unhinted fonts-dejavu-core \
    && if [ -f /tmp/certs/zscaler-root-ca.pem ]; then \
         cp /tmp/certs/zscaler-root-ca.pem /usr/local/share/ca-certificates/zscaler-root-ca.crt \
         && update-ca-certificates; \
       fi \
    && rm -rf /var/lib/apt/lists/* /tmp/certs

WORKDIR /srv
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

ENV CONCERTS_DIR=/concerts
ENTRYPOINT ["concert-posters"]
