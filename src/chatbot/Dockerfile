# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY src/chatbot/requirements.txt .

RUN pip install --no-cache-dir --require-hashes -r requirements.txt

FROM base AS test

COPY src/chatbot/src src
COPY src/chatbot/tests tests

RUN python -m unittest discover -s tests -v \
  && touch /tmp/chatbot-tests-passed

FROM base

# BuildKit skips unused stages, so depend on the test marker to require tests before building the release.
COPY --from=test /tmp/chatbot-tests-passed /tmp/chatbot-tests-passed

COPY src/chatbot/src src
COPY src/chatbot/run.py .

ARG CHATBOT_PORT=7860
EXPOSE ${CHATBOT_PORT}

CMD ["python", "run.py"]
