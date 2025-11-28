FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/base.requirements.txt
COPY microservices/log_resolver_service/requirements.txt /app/service.requirements.txt

RUN pip install --no-cache-dir -r /app/base.requirements.txt -r /app/service.requirements.txt

COPY . /app

EXPOSE 8000

CMD ["uvicorn", "microservices.log_resolver_service.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
