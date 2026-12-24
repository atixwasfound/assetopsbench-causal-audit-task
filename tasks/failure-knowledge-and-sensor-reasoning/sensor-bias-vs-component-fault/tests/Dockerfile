FROM python:3.12.8-slim

RUN mkdir -p /tests /logs/verifier /app/output

COPY verify.py /tests/verify.py
COPY test.sh /tests/test.sh
RUN chmod +x /tests/test.sh

WORKDIR /tests
