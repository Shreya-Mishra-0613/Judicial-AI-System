from fastapi import FastAPI
from services.orchestrator import process_case

app = FastAPI()


@app.get("/")
def root():
    return {"status": "active", "message": "Samarth AI Agent API is running. Visit /docs for API documentation."}

@app.post("/submit_case")
def submit_case(text: str):

    result = process_case(text)

    return result