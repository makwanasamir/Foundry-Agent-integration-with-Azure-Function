import azure.functions as func
import logging
import os
import json
import openai
from azure.identity import DefaultAzureCredential, CredentialUnavailableError
from azure.ai.projects import AIProjectClient

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)

@app.route(route="model_https")
def model_https(req: func.HttpRequest) -> func.HttpResponse:
    
    # ── 0. Initialize variables ───────────────────────────────────────
    MODEL_NAME = os.environ.get("ModelName")
    DEFAULT_SYSTEM_PROMPT = "You are a helpful writing assistant"
    prompt = req.params.get('message')

    if not prompt:
        return func.HttpResponse(
            "Missing 'message' parameter in the request",
            status_code=400,
        )
    
    if not MODEL_NAME:
        logging.error("Missing required setting: ModelName")
        return func.HttpResponse(
            json.dumps({"error": "Missing ModelName configuration"}),
            status_code=500,
            mimetype="application/json"
        )

    # ── 1. Read connection string ───────────────────────────────────────
    conn_str = os.environ.get("AIProjectConnString")
    if not conn_str:
        logging.error("Missing required setting: AIProjectConnString")
        return func.HttpResponse(
            json.dumps({"error": "Missing AIProjectConnString configuration"}),
            status_code=500,
            mimetype="application/json"
        )
    
    # ── 2. Authenticate & create client ─────────────────────────────────
    try:
        project_client = AIProjectClient(
            endpoint=conn_str,
            credential=DefaultAzureCredential(),
        )
    except CredentialUnavailableError as exc:
        logging.error("DefaultAzureCredential could not obtain a token", exc_info=True)
        return func.HttpResponse(
            json.dumps({"error": "Authentication failure – check managed identity / local credentials"}),
            status_code=500,
            mimetype="application/json"
        )
    except Exception as exc:
        logging.error("Failed to initialize AIProjectClient", exc_info=True)
        return func.HttpResponse(
            "Internal Server Error: Failed to create project client",
            status_code=500
        )
        
    # ── 3. Get OpenAI-compatible client ─────────────────────────────────
    try:
        openai_client = project_client.get_openai_client(api_version="2024-10-21")
    except Exception as exc:
        logging.error("Failed to initialize get_openai_client()", exc_info=True)
        return func.HttpResponse(
            "Internal Server Error: Failed to create OpenAI client",
            status_code=500
        )

    # ── 4. Call model ────────────────────────────────────────────────────
        
    try:
        # # v1.x
        completion = openai_client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        
        content = completion.choices[0].message.content

        if not content:
            content = "(empty response from model)"

        payload = {
            "response": content,
            "model": MODEL_NAME
        }

        return func.HttpResponse(
            body=json.dumps(payload, ensure_ascii=False),
            status_code=200,
            mimetype="application/json"
        )
    except Exception as e:
        logging.error(f"An error occurred: {str(e)}")
        import traceback
        logging.error(traceback.format_exc())
        return func.HttpResponse(
            "Internal Server Error: " + str(e),
            status_code=500
        )