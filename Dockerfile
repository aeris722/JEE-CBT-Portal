FROM node:22-bookworm-slim AS client
WORKDIR /build
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt npm ci --no-audit --no-fund
COPY ui.js ./
COPY docs/solar.js ./docs/
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /srv/lakshya
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY runtime.txt ./
RUN --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir -r runtime.txt
COPY --chmod=644 app.py engine.py index.html host.py ./
COPY --chmod=644 static/logo.svg static/style.css static/lakshya.css ./static/
COPY --from=client /build/static/vendor ./static/vendor
RUN chmod 755 static && mkdir -m 700 .private && chown 1000:1000 .private
USER 1000:1000
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD ["python","-c","import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','3000')+'/healthz',timeout=3).read()"]
CMD ["python","host.py"]
