"""HTTP endpoints, one module per resource.

To add endpoints, drop a new module in this folder that defines ``router = APIRouter(prefix="/api/...",
tags=[...])``. ``app/main.py`` finds every module here (names starting with ``_`` are skipped) and includes its
``router`` automatically, so no existing file needs editing. Routers contain no model, pandas or SQL code: they
call the functions in ``app/services``.
"""
