FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt --no-cache-dir
COPY src/ src/
COPY data/mock/ data/mock/
ENV PYTHONPATH=/app/src
EXPOSE 8000
CMD ["sh", "-c", "uvicorn mcp_server.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
