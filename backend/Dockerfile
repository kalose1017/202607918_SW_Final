FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY pyproject.toml alembic.ini ./
COPY app ./app
COPY alembic ./alembic
COPY seed ./seed
RUN pip install --no-cache-dir .

# 데이터(SQLite) 폴더. compose에서 볼륨으로 연결합니다.
RUN mkdir -p /data
EXPOSE 8000

# api 컨테이너 기본 명령. worker 컨테이너는 compose에서 명령을 바꿔 실행합니다.
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
