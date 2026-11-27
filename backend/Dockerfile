# Official Playwright image: Python + Chromium + all the system libraries Chromium needs.
# Keep this tag equal to the playwright version in requirements.txt.
FROM mcr.microsoft.com/playwright/python:v1.65.2-noble

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV PYTHONUNBUFFERED=1
# Render sets $PORT; default to 8000 when running locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
