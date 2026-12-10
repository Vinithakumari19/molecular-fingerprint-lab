# Backend

From the repository root, install dependencies and start the backend.

```sh
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app:app --reload
python -m unittest discover -s backend/tests
```

| Route | Response |
| --- | --- |
| GET / | Service status |
| GET /health | Service status and registry counts |
| GET /molecules | Registry records with optional category and search filters |
| GET /molecules/{molecule_id} | One registered molecule |
| GET /categories | Category metadata and member IDs |
| GET /compare | Hydration comparison, defaulting to 1-propanol and 2-propanol |

Use molecule_a and molecule_b on /compare to select two registry IDs.
Invalid requests return a JSON detail string with an HTTP 422 or 404.
Comparison returns the existing status contract used by the frontend.
Success includes feature means keyed by molecule ID. Missing or incomplete
research data returns data_not_available, and an invalid dataset returns
error. Both include a message and omit comparison values.

See [the hydration CSV format](../data/README.md) for the import procedure.
The registry checks IDs, category consistency, duplicate records, SMILES,
formulas and molecular weights when it loads the JSON catalogue.
