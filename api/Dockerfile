FROM python:3.13-slim
WORKDIR /code
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
COPY api api
COPY site/src/text site/src/text
COPY data/out data/out
COPY data/accuracy.json data/backtest.json data/
RUN useradd --no-create-home reader
USER reader
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://localhost:8000/health')"]
CMD ["fastapi", "run", "api/main.py", "--port", "8000"]
