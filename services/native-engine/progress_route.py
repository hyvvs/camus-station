"""Protected, read-only native progress projection; no schema/format migration."""
import asyncio
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from starlette.routing import Match

PATH="/api/mastery-paths/reading/records"
PROGRESS="material_id, latest_locator, latest_percentage, furthest_locator, furthest_percentage, updated_at"
ACTIVITIES="activity_id, material_id, extension_id, action, locator, result_type, created_at"

def read_records(learning_root):
    root=Path(learning_root)
    # Match the pinned native V2 root without calling its migrating constructor.
    if (root/".v1-migration-in-progress").exists() or (root/"mastery/.v1-migration-in-progress").exists():
        raise ValueError("Native progress migration is in progress")
    candidates=[root/"mastery/mastery.sqlite3",root/"mastery.sqlite3"]
    db=next((path for path in candidates if path.is_file()),None)
    if db is None:
        if any(root.glob("*.json")) or any((root/"mastery").glob("*.json")):
            raise ValueError("Legacy progress needs native migration review")
        return {"progress":[],"activities":[]}
    with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)) as connection:
        connection.row_factory=sqlite3.Row
        connection.execute("PRAGMA query_only=ON")
        progress=[dict(row) for row in connection.execute("SELECT "+PROGRESS+" FROM reading_progress ORDER BY updated_at DESC, material_id ASC")]
        activities=[dict(row) for row in connection.execute("SELECT "+ACTIVITIES+" FROM reading_activities ORDER BY created_at DESC, activity_id DESC LIMIT 200")]
    return {"progress":progress,"activities":activities}

def install_progress_route(app,root_for_current_user,require_learning,validate,auth_enabled=lambda:True):
    # A full native module always keeps its own original handler.
    if any(route.matches({"type":"http","method":"GET","path":PATH,"root_path":"","headers":[],"query_string":b""})[0]==Match.FULL for route in app.routes):return
    @app.get(PATH,dependencies=[Depends(require_learning)],include_in_schema=False)
    async def records():
        if os.environ.get("CAMUS_LOCAL_WORKSPACE")!="1" or not auth_enabled():raise HTTPException(404,"Not found")
        try:
            value=await asyncio.to_thread(read_records,root_for_current_user())
            value=validate(value)
        except (ValueError,sqlite3.Error,OSError):
            raise HTTPException(503,"Learning progress is unavailable. Your stored data was kept unchanged.") from None
        return JSONResponse(value,headers={"Cache-Control":"no-store"})
