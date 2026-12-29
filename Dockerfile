FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# A named volume mounted here inherits this ownership, so the non-root user can write.
RUN mkdir /data && chown appuser /data
ENV REPORT_DIR=/data
USER appuser
