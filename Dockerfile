
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common ./common
COPY provider ./provider
COPY search ./search
COPY scripts ./scripts

RUN useradd --create-home appuser

USER appuser

CMD ["uvicorn", "provider.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
