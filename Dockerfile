FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml .
RUN pip install -e "." --no-cache-dir
COPY src/ src/
COPY data/mock/ data/mock/
EXPOSE 8000
CMD ["uvicorn", "src.mcp_server.main:app", "--host", "0.0.0.0", "--port", "8000"]
