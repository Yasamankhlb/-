FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY policy_config.yaml style_profile.md schema.sql ./
COPY scripts ./scripts

RUN pip install --no-cache-dir -e .

CMD ["python", "-m", "telegram_assistant.main"]
