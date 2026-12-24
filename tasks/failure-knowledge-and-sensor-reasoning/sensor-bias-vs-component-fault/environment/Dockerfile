FROM python:3.12.8-slim

RUN useradd --create-home --uid 1001 --shell /bin/bash agent

WORKDIR /app
RUN mkdir -p /app/input/data /app/output && chown -R agent:agent /app

COPY --chown=agent:agent causal_graph.json /app/input/causal_graph.json
COPY --chown=agent:agent input/catalog_snapshot.json /app/input/catalog_snapshot.json
COPY --chown=agent:agent data/ /app/input/data/

USER 1001:1001
CMD ["sleep", "infinity"]
