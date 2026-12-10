# TasteOS API (FastAPI). Build from the REPO ROOT so B's models/ and C's genai/ packages
# can be imported in-process by the adapters:
#   docker build -f app/Dockerfile -t tasteos-api .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/srv:/srv/backend

WORKDIR /srv
RUN useradd --create-home --uid 1000 app

# app dependencies, then B's / C's if they ship a requirements.txt
COPY app/requirements.txt app/requirements.txt
RUN pip install -r app/requirements.txt
COPY models/ models/
COPY genai/ genai/
# B's registered model unpickles models.src.recommender, which imports A's tasteos_data.tagger
COPY data/tasteos_data/ data/tasteos_data/
RUN for f in models/requirements.txt genai/requirements.txt; do \
      if [ -f "$f" ]; then pip install -r "$f"; fi; \
    done

COPY app/backend/tasteos_api backend/tasteos_api

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

CMD ["uvicorn", "tasteos_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
