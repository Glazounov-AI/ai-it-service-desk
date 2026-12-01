FROM python:3.14.4-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN groupadd -g 10001 app && useradd -u 10001 -g app -M app && mkdir -p /data && chown app:app /data
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY service_desk /app/service_desk
COPY config /app/config
COPY knowledge-base /app/knowledge-base
COPY profiles /app/profiles
COPY prompts /app/prompts
COPY generation /app/generation
USER 10001:10001
EXPOSE 9992
CMD ["python", "-m", "uvicorn", "service_desk.api:app", "--host", "0.0.0.0", "--port", "9992"]
