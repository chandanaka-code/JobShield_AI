FROM python:3.11-slim

# Install Tesseract OCR (needed for image and scanned-PDF text)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python packages first (faster rebuilds)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project
COPY . .

# Render supplies the PORT variable
CMD gunicorn app:app --bind 0.0.0.0:${PORT:-5000}