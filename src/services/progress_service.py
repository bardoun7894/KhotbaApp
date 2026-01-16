import time
from typing import Dict, Any, Optional

class ProgressService:
    def __init__(self):
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def start_job(self, job_id: str, total_steps: int = 100):
        self._jobs[job_id] = {
            "status": "processing",
            "message": "Starting...",
            "percent": 0,
            "start_time": time.time(),
            "last_update": time.time(),
            "total_steps": total_steps,
            "current_step": 0,
            "complete": False,
            "error": None,
            "khutba_id": None
        }

    def update_progress(self, job_id: str, message: str, step_increment: int = 0, percent: Optional[int] = None):
        if job_id not in self._jobs:
            return
        
        job = self._jobs[job_id]
        job["message"] = message
        job["last_update"] = time.time()
        
        if step_increment:
            job["current_step"] += step_increment
            # Calculate percent based on steps if not explicit
            if percent is None and job["total_steps"] > 0:
                job["percent"] = min(99, int((job["current_step"] / job["total_steps"]) * 100))
        
        if percent is not None:
            job["percent"] = percent

    def complete_job(self, job_id: str, khutba_id: int):
        if job_id not in self._jobs:
            return
        
        self._jobs[job_id].update({
            "status": "complete",
            "message": "Completed successfully",
            "percent": 100,
            "complete": True,
            "khutba_id": khutba_id
        })

    def fail_job(self, job_id: str, error: str):
        if job_id not in self._jobs:
            return
            
        self._jobs[job_id].update({
            "status": "error",
            "message": f"Error: {error}",
            "error": error,
            "complete": True # Stop polling
        })

    def get_status(self, job_id: str) -> Dict[str, Any]:
        job = self._jobs.get(job_id)
        if not job:
            return {"status": "not_found", "complete": True}
        
        # Add elapsed time
        job_data = job.copy()
        job_data["elapsed"] = int(time.time() - job["start_time"])
        return job_data

# Global instance
progress_service = ProgressService()
