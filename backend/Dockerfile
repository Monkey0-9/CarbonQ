FROM python:3.11-slim
WORKDIR /srv
COPY pyproject.toml .
RUN pip install --no-cache-dir fastapi uvicorn "psycopg[binary]" "pydantic>=2" sqlalchemy pandas numpy scikit-learn lightgbm
COPY app ./app
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
