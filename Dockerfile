FROM python:3.12-slim AS base

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py database.py parser.py ./

FROM base AS test

COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY tests/ ./tests/

RUN python -m pytest -q

FROM base AS production

WORKDIR /data

ENTRYPOINT ["python", "/app/main.py"]