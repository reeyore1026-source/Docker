# 백엔드 컨테이너가 모두 같이 쓰는 이미지. 어떤 API 를 켤지는 SERVICE 환경변수가 정한다.
FROM harbor.team3/base/python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Seoul
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services.py entry.py ./
COPY team-api ./team-api
COPY city-api ./city-api
RUN useradd --system --uid 10001 app
USER app
CMD ["python", "entry.py"]
