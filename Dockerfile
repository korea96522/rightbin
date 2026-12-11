FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=5057

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY rightbin ./rightbin
COPY data ./data
COPY static ./static
COPY templates ./templates
COPY run.py ./

RUN mkdir -p var

EXPOSE 5057
CMD ["python", "run.py"]
