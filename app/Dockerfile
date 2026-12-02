FROM python:3.11-slim

WORKDIR /workspace

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8501

CMD ["streamlit", "run", "app/Mapa_tras_pieszych.py", "--server.address=0.0.0.0", "--server.port=8501"]
