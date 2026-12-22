@echo on
wt.exe pwsh -NoExit -Command ".\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"