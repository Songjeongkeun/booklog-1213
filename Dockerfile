# 1단계: 화면(React + Vite) 빌드
FROM node:20-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# 2단계: FastAPI 서버가 API와 빌드된 화면을 같은 출처로 제공
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    STATIC_DIR=/app/static \
    DB_PATH=/data/booklog.db
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY --from=frontend /frontend/dist /app/static
RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
