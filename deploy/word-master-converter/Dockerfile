FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
RUN apt-get update -qq && apt-get install -y --no-install-recommends libreoffice-writer fonts-lato fonts-liberation fonts-hosny-amiri python3 python3-venv ca-certificates && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir Flask==3.1.3 gunicorn==23.0.0 python-docx==1.2.0 PyMuPDF==1.26.7
RUN useradd --create-home --uid 10001 converter
COPY converter_app.py /app/converter_app.py
WORKDIR /app
USER converter
RUN /opt/venv/bin/python converter_app.py
CMD ["/bin/sh","-c","exec /opt/venv/bin/gunicorn --workers 1 --threads 1 --timeout 120 --bind 0.0.0.0:${PORT:-10000} converter_app:app"]
