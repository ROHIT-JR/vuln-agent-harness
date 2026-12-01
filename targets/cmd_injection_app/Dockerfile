# Sandbox image for the demo target. Built by vulnagent/sandbox/docker_runner.py.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Run as a normal user, never root.
RUN useradd --create-home --uid 10001 sandbox
WORKDIR /app
COPY . /app
USER sandbox
