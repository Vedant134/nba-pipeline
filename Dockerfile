FROM python:3.12-slim

WORKDIR /app

# Install system deps needed by some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first (cached layer — only rebuilds when requirements change)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# In Cloud Run, dbt must find the project file relative to the dbt/ subdirectory.
# run_pipeline.py handles this by running dbt from dbt/ explicitly.
ENV PYTHONUNBUFFERED=1

CMD ["python", "run_pipeline.py"]
