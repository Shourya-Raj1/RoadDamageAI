
from fastapi import FastAPI

app = FastAPI(title="Road Damage AI")

@app.get("/")
def home():
    return {
        "project": "Road Damage Detection AI",
        "status": "Backend is running"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}
