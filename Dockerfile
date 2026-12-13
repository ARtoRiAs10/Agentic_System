# syntax=docker/dockerfile:1
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY benchmarks ./benchmarks
COPY app.py ./app.py
RUN pip install --no-cache-dir ".[dashboard]" \
 && useradd -m appuser \
 && mkdir -p data/state benchmarks/results \
 && chown -R appuser:appuser /app
USER appuser
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import agentic_system; assert agentic_system.__version__"
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
