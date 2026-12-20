FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY start.py main.py decision_service.py api_docs.py examples.py models.py currency.py excel_reader.py quote_excel.py quote_analysis.py ./
COPY swagger/ ./swagger/
USER 10001
EXPOSE 8000
CMD ["python", "start.py", "--cloud"]
