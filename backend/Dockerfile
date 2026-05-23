FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install minimal build deps that may be required for some wheels
RUN apt-get update \
	&& apt-get install -y --no-install-recommends gcc libffi-dev build-essential \
	&& rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker cache
COPY requirements.txt ./

# Upgrade pip and install dependencies
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy application source
COPY . /app

# Ensure static reports directory exists for PDF output
RUN mkdir -p /app/static/reports

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
