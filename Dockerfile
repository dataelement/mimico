FROM docker:28-cli AS cli
FROM python:3.12-slim-bookworm
COPY --from=cli /usr/local/bin/docker /usr/local/bin/docker
COPY requirements.txt /opt/app/
RUN --mount=type=secret,id=proxy_ca,target=/run/build-ca.pem \
    if test -s /run/build-ca.pem; then export PIP_CERT=/run/build-ca.pem; fi && \
    python -m pip install --no-cache-dir -r /opt/app/requirements.txt deepseek-harness-sdk==0.3.0rc2 && \
    python -c 'import ctypes; ctypes.CDLL("libseccomp.so.2")' && \
    ln -s /usr/local/bin/python3 /usr/bin/python3
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp DSH_HOME=/tmp/dsh
COPY . /opt/app/
RUN chmod -R a+rX /opt/app && ln -s /opt/app /opt/mimico && \
    cp /opt/app/harness/runner.py /opt/app/harness/context.patch.yml /opt/app/ && \
    cp -r /opt/app/sdk /opt/mimico-sdk
WORKDIR /work
USER 1000:1000
CMD ["python", "-I", "/opt/app/deploy/start.py"]
