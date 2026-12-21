FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates fontconfig fonts-dejavu-core tesseract-ocr-eng libgl1 libgomp1 && curl -fL --retry 3 https://github.com/Audiveris/audiveris/releases/download/5.11.0/Audiveris-5.11.0-ubuntu22.04-x86_64.deb -o /tmp/aud.deb && echo 'ae714594f40e54b1a4951fc3f914f08ae38fe5d07b7f2283b1a904fdb6e0a318  /tmp/aud.deb' | sha256sum -c - && apt-get install -y --no-install-recommends /tmp/aud.deb && rm -rf /tmp/aud.deb /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 1000 score
COPY --chown=score:score . .
ENV HOME=/home/score PORT=7860 JAVA_TOOL_OPTIONS="-Djava.awt.headless=true" PYTHONUNBUFFERED=1
USER score
EXPOSE 7860
CMD ["sh","-c","exec uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log"]
