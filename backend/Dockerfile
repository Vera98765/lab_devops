FROM python:3.12

WORKDIR /app

RUN pip install --no-cache-dir pdm

COPY pyproject.toml pdm.lock README.md ./
COPY src/ ./src/

RUN pdm install --prod --no-editable

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8080

ENTRYPOINT ["python", "-m", "user_backend"]
