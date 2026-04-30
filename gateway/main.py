import os
import httpx
from fastapi import FastAPI, HTTPException, Depends, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from typing import Literal
import uvicorn

LLAMA_URL = os.getenv("LLAMA_URL", "http://hy-mt-api:8000/v1/chat/completions")
API_KEY = os.getenv("API_KEY", "")

SYSTEM_PROMPT = (
    "You are a professional translation engine. "
    "Only return translated content. "
    "Do not explain anything. "
    "Keep formatting unchanged."
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

app = FastAPI(
    title="Hy-MT Translation Gateway",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=8192, description="Text to translate")
    source_lang: Literal["auto", "zh", "en"] = Field("auto", description="Source language")
    target_lang: Literal["zh", "en"] = Field(..., description="Target language")


class TranslateResponse(BaseModel):
    translation: str
    source_lang: str
    target_lang: str


def build_prompt(text: str, source: str, target: str) -> str:
    if source == "auto":
        return f"Translate to {target}:\n{text}"
    return f"Translate from {source} to {target}:\n{text}"


async def verify_api_key(x_api_key: str | None = Security(api_key_header)) -> None:
    if not API_KEY:
        return
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid or missing API Key")


@app.post("/translate", response_model=TranslateResponse)
async def translate(req: TranslateRequest, _=Depends(verify_api_key)):
    prompt = build_prompt(req.text, req.source_lang, req.target_lang)

    payload = {
        "model": "hy-mt",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(LLAMA_URL, json=payload)
            r.raise_for_status()
            data = r.json()
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Translation service temporarily unavailable")
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Translation service unreachable")

    try:
        translated = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError):
        raise HTTPException(status_code=502, detail="Unexpected response from translation service")

    return TranslateResponse(
        translation=translated,
        source_lang=req.source_lang,
        target_lang=req.target_lang,
    )


@app.get("/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(LLAMA_URL.replace("/v1/chat/completions", "/health"))
            r.raise_for_status()
            return {"status": "ok", "upstream": "reachable"}
    except Exception:
        raise HTTPException(status_code=503, detail="Upstream service unavailable")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
