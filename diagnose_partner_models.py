"""
Ask My Blog - Part 5, Step 1 (follow-up)
Test the PARTNER models - Google Gemini and xAI Grok - by name.

These are hosted by Google / xAI rather than on OCI's own GPUs, and they did
NOT appear in the model list our first diagnostic used. So that script never
tried them. This one calls each by name, on-demand, in our region - first via
the OCI SDK, then (for any that work) from inside the database.

    python diagnose_partner_models.py
"""

import json
import os

import oci
from dotenv import load_dotenv

from db import get_connection
from genai_settings import CHAT_URL, CREDENTIAL_NAME, GENAI_HOST

load_dotenv()

PARTNER_MODELS = [
    "google.gemini-2.5-pro",
    "google.gemini-2.5-flash",
    "google.gemini-2.5-flash-lite",
    "xai.grok-4.3",
    "xai.grok-4.20",
    "xai.grok-4",
    "xai.grok-4-fast",
    "xai.grok-4.1-fast",
    "xai.grok-3",
    "xai.grok-3-mini",
]

TEST_PROMPT = "In one short sentence: what is Oracle Integration?"

config = {
    "user": os.environ["OCI_USER_OCID"],
    "tenancy": os.environ["OCI_TENANCY_OCID"],
    "fingerprint": os.environ["OCI_FINGERPRINT"],
    "key_file": os.path.expanduser(os.environ["OCI_PRIVATE_KEY_FILE"]),
    "region": os.environ.get("OCI_GENAI_REGION", "uk-london-1"),
}
compartment = os.environ["OCI_COMPARTMENT_OCID"]
oci.config.validate_config(config)

api = oci.generative_ai_inference.models
client = oci.generative_ai_inference.GenerativeAiInferenceClient(
    config, service_endpoint=f"https://{GENAI_HOST}"
)

print(f"Region: {config['region']}\n")
print("A. Partner models, on-demand, via the OCI SDK\n")
working = []
for name in PARTNER_MODELS:
    details = api.ChatDetails(
        compartment_id=compartment,
        serving_mode=api.OnDemandServingMode(model_id=name),
        chat_request=api.GenericChatRequest(
            api_format="GENERIC",
            messages=[api.UserMessage(content=[api.TextContent(text=TEST_PROMPT)])],
            max_tokens=300,
        ),
    )
    try:
        client.chat(details)
        working.append(name)
        print(f"   OK      {name}")
    except oci.exceptions.ServiceError as e:
        print(f"   FAILED  {name:32} {e.status} - {e.message[:70]}")

if working:
    print("\nB. The working ones, called FROM THE DATABASE\n")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            for name in working:
                params = json.dumps({
                    "provider": "ocigenai",
                    "credential_name": CREDENTIAL_NAME,
                    "url": CHAT_URL,
                    "model": name,
                    "chatRequest": {"maxTokens": 300},
                })
                try:
                    cursor.execute(
                        "select dbms_vector.utl_to_generate_text(:p, json(:params)) from dual",
                        p=TEST_PROMPT, params=params,
                    )
                    (answer,) = cursor.fetchone()
                    text = " ".join(str(answer or "").split())[:70]
                    print(f"   OK      {name:32} \"{text}...\"")
                except Exception as e:  # noqa: BLE001
                    print(f"   FAILED  {name:32} {str(e).splitlines()[0][:80]}")

print("\nDone.")