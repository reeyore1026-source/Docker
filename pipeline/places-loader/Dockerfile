FROM python:3.12-slim
ENV TZ=Asia/Seoul PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY load_places.py ./
USER nobody
# 한 번 실행하고 종료한다 (places_geo.csv 를 city.places 토픽에 넣는다)
CMD ["python", "-B", "load_places.py"]
