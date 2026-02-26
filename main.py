import os
import sys
import json
import traceback
from io import StringIO
from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(
    api_key=os.environ.get("GROQ_API_KEY", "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"),
    base_url="https://api.groq.com/openai/v1"
)

# --- Request model ---
class CodeRequest(BaseModel):
    code: str

# --- Tool: Execute Python code ---
def execute_python_code(code: str) -> dict:
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        exec(code, {})
        output = sys.stdout.getvalue()
        return {"success": True, "output": output}
    except Exception:
        output = traceback.format_exc()
        return {"success": False, "output": output}
    finally:
        sys.stdout = old_stdout

# --- AI: Analyze error and return line numbers ---
def analyze_error_with_ai(code: str, tb: str) -> List[int]:
    prompt = f"""Analyze this Python code and its error traceback.
Identify the line number(s) where the error occurred.

CODE:
{code}

TRACEBACK:
{tb}

Reply with ONLY valid JSON, no extra text, no markdown.
Format: {{"error_lines": [3]}}
Return only the line numbers where the error is located."""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": "You are a Python error analysis tool. Reply with ONLY valid JSON in this format: {\"error_lines\": [line_numbers]}. No extra text."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"}
    )

    result = json.loads(response.choices[0].message.content)
    return result.get("error_lines", [])

# --- Main endpoint ---
@app.post("/code-interpreter")
async def code_interpreter(request: CodeRequest):
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")

    # Step 1: Execute the code
    execution = execute_python_code(request.code)

    # Step 2: If success, return immediately
    if execution["success"]:
        return {"error": [], "result": execution["output"]}

    # Step 3: If error, use AI to find line numbers
    error_lines = analyze_error_with_ai(request.code, execution["output"])

    return {"error": error_lines, "result": execution["output"]}