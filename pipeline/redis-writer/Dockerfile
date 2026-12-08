FROM python:3.12-slim
ENV TZ=Asia/Seoul PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY redis_writer.py ./
USER nobody
CMD ["python", "-B", "redis_writer.py"]
