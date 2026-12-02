FROM docker.arvancloud.ir/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY core/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY core/ .

EXPOSE 8000