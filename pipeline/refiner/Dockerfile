FROM python:3.12-slim
ENV TZ=Asia/Seoul PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY transform.py refiner.py ./
# 설정은 환경변수로 받는다 (KAFKA_BOOTSTRAP, TOPIC_* 등). 로그는 stdout 으로 나간다.
USER nobody
CMD ["python", "-B", "refiner.py"]
