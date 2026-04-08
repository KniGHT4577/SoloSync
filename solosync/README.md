# SoloSync Backend

Production-ready starter structure for a FastAPI backend with clear separation across configuration, database access, models, schemas, routes, and services.

## Project Structure

```text
solosync/
├── app/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── routes/
│   ├── schemas/
│   ├── services/
│   ├── __init__.py
│   └── main.py
├── .env
├── README.md
└── requirements.txt
```

## Getting Started

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the application from the `solosync` directory:

```bash
uvicorn app.main:app --reload
```

4. Open the docs at `http://127.0.0.1:8000/docs`.

## Notes

- The default database is SQLite for easy local startup.
- Authentication endpoints are scaffolded and ready for expansion.
- Replace the `.env` secret values before deploying to production.
