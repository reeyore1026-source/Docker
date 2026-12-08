FROM python:3.12-slim
ENV TZ=Asia/Seoul PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY collector.py ./
USER nobody
# 5분마다 한 번 실행하고 종료하는 방식이 아니라, 컨테이너 안에서 5분 간격으로 반복한다.
CMD ["python", "-B", "collector.py"]
