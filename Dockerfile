FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/monitor
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m monitor
COPY app app
COPY dashboard dashboard
COPY .streamlit/config.toml .streamlit/config.toml
COPY migrations migrations
COPY alembic.ini .
USER monitor
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--no-access-log"]
