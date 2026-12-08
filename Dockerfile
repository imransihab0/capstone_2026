FROM python:3.12-slim

WORKDIR /app

# OpenMP runtime required by XGBoost on Linux
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY services/ml-inference/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/ml-inference/ .

# Ensure .joblib models match the container's exact scikit-learn version
RUN python train.py

EXPOSE 8001

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
