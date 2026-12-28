FROM python:3.12.8-slim

RUN useradd --create-home --uid 1001 --shell /bin/bash agent

WORKDIR /app
RUN mkdir -p /app/input/data /app/output /logs/agent /logs/artifacts /solution \
    && chown -R agent:agent /app/output /logs
COPY causal_graph.json /app/input/causal_graph.json
COPY input/catalog_snapshot.json /app/input/catalog_snapshot.json
COPY data/ /app/input/data/
RUN chmod -R a=rX /app/input

USER 1001:1001
CMD ["sleep", "infinity"]
