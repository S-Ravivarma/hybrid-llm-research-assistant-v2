FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 BIND_ADDRESS=0.0.0.0 HF_HOME=/models FASTEMBED_CACHE_PATH=/models/fastembed
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["python", "run.py"]
