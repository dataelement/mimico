FROM python:3.12-slim-bookworm
RUN --mount=type=secret,id=proxy_ca,target=/run/build-ca.pem \
    if test -s /run/build-ca.pem; then export PIP_CERT=/run/build-ca.pem; fi && \
    python -m pip install --no-cache-dir deepseek-harness-sdk==0.3.0rc2
ENV HOME=/tmp DSH_HOME=/tmp/dsh PYTHONDONTWRITEBYTECODE=1
COPY --chmod=0555 runner.py context.patch.yml /opt/mimico/
WORKDIR /work
USER 65534
ENTRYPOINT ["python", "-I", "-u", "/opt/mimico/runner.py"]
