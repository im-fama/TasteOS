# TasteOS API (FastAPI). Build context: app/backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv
RUN useradd --create-home --uid 1000 app

COPY app/backend/requirements.txt .
RUN pip install -r requirements.txt

COPY app/backend/tasteos_api ./tasteos_api
COPY genai ./genai

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

CMD ["uvicorn", "tasteos_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
