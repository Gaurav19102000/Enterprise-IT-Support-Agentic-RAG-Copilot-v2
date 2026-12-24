from pathlib import Path
import time
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException, Header
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.rag.workflow import ask
from app.rag.vectorstore import add_documents 
from app.services.ingetion import load_file, chunk_documents, SUPPORTED
from app.services.audit import write_audit
from langchain_core.callbacks import UsageMetadataCallbackHandler

router = APIRouter(prefix="/api")
settings = get_settings()

class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=3000)


@router.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


@router.post("/chat")
def chat(payload: ChatRequest):
    request_id = str(uuid.uuid4())
    start_time = time.perf_counter()

    try:
        usage_callback = UsageMetadataCallbackHandler()

        result = ask(
            payload.question,
            callbacks=[usage_callback],
        )

        usage = usage_callback.usage_metadata.get(settings.groq_model, {})

        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        total_tokens = usage.get("total_tokens", 0)

        estimated_cost_usd = None

        if usage:
            estimated_cost_usd = round(
                (
                    input_tokens * settings.groq_input_cost_per_million
                    + output_tokens * settings.groq_output_cost_per_million
                ) / 1_000_000,
                8,
            )

        total_latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        write_audit(
            question=payload.question,
            source_used=result["source_used"],
            trace=result.get("trace", []),
            request_id=request_id,
            total_latency_ms=total_latency_ms,
            node_timings=result.get("node_timings", []),
            status="success",
            model=settings.groq_model,
            input_tokens=input_tokens if usage else None,
            output_tokens=output_tokens if usage else None,
            total_tokens=total_tokens if usage else None,
            estimated_cost_usd=estimated_cost_usd,
        )

        return {
            "answer": result["answer"],
            "source_used": result["source_used"],
            "trace": result.get("trace", []),
            "citations": result.get("citations", []),
            "rewritten_query": result.get("current_query", payload.question),
        }

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/ingest")
async def ingest(file: UploadFile = File(...), x_admin_key: str = Header(default="")):
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(status_code=400, detail=f"Supported: {', '.join(sorted(SUPPORTED))}")
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / Path(file.filename).name
    dest.write_bytes(await file.read())
    docs = load_file(dest)
    chunks = chunk_documents(docs)
    ids = add_documents(chunks)
    return {"message": "Document indexed", "file": dest.name, "chunks": len(chunks), "ids_created": len(ids)}