from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
import asyncio
import json

from src.services.progress_service import progress_service

router = APIRouter(prefix="/progress", tags=["progress"])

@router.get("/stream/{job_id}")
async def stream_progress(request: Request, job_id: str):
    async def event_stream():
        while True:
            if await request.is_disconnected():
                break
                
            status = progress_service.get_status(job_id)
            
            # Send event
            yield f"data: {json.dumps(status)}\n\n"
            
            if status.get("complete"):
                break
                
            await asyncio.sleep(1) # Update every second
            
    return StreamingResponse(event_stream(), media_type="text/event-stream")
