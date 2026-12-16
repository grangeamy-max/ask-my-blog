# Ask My Blog - Part 5, Step 1
# Before building anything, find out what we can ACTUALLY call in this region:

#  A. Which chat models answer on-demand?        (OCI Python SDK)
#  B. Which rerank models answer on-demand?      (OCI Python SDK)
#  C. Can the DATABASE call those chat models?   (DBMS_VECTOR.UTL_TO_GENERATE_TEXT)
#  D. Can the DATABASE rerank via OCI GenAI?     (DBMS_VECTOR.UTL_TO_RERANK - documented as unsupported!)

# Every test uses a tiny prompt, so the whole run costs a fraction of a cent.

import json
import os
import oci
from dotenv import load_dotenv
from db import get_connection
from genai_settings import CHAT_URL, CREDENTIAL_NAME, GENAI_HOST, RERANK_URL

load_dotenv()

config = {
    "user": os.environ["OCI_USER_OCID"],
    "tenancy": os.environ["OCI_TENANCY_OCID"],
    "fingerprint": os.environ["OCI_FINGERPRINT"],
    "key_file": os.path.expanduser(os.environ["OCI_PRIVATE_KEY_FILE"]),
    "region": os.environ.get("OCI_GENAI_REGION", "uk-london-1"),
}

compartment = os.environ["OCI_COMPARTMENT_OCID"]
oci.config.validate_config(config)

models_api = oci.generative_ai.models
inference_api = oci.generative_ai_inference.models
mgmt = oci.generative_ai.GenerativeAiClient(config)

client = oci.generative_ai_inference.GenerativeAiInferenceClient(
    config, service_endpoint=f"https://{GENAI_HOST}"
)

TEST_PROMPT = "In one short sentence: what is Oracle Integration?"
TEST_QUESTION = "How do I schedule an integration to run on weekdays?"
TEST_DOCS = [
    "Step 7 - Click on Integrations. Step 8 - Click on Create.",
    "Use BYDAY=MO,TU,WE,TH,FR in the iCal expression to run only on weekdays.",
    "PL/SQL cursors act as a pointer to the results of a query.",
]

# --- Which models exist here? (one entry per name) -------------------------
all_models = {}
for m in mgmt.list_models(compartment_id=compartment).data.items:
    all_models.setdefault(m.display_name, m)

chat_models = sorted(n for n, m in all_models.items() if "CHAT" in (m.capabilities or []))
rerank_models = sorted(n for n in all_models if "rerank" in n)


def short(error):
    return f"{error.status} - {error.message[:70]}"

# --- A. Chat models, on-demand, via the SDK --------------------------------
def try_chat(name):
    if name.startswith("cohere."):
        request = inference_api.CohereChatRequest(message=TEST_PROMPT, max_tokens=300)
    else:
        request = inference_api.GenericChatRequest(
            api_format="GENERIC",
            messages=[inference_api.UserMessage(
                content=[inference_api.TextContent(text=TEST_PROMPT)]
            )],
            max_tokens=300,
        )
    details = inference_api.ChatDetails(
        compartment_id=compartment,
        serving_mode=inference_api.OnDemandServingMode(model_id=name),
        chat_request=request,
    )
    client.chat(details)

print("A. Chat models (on-demand, via the OCI SDK)\n")
callable_chat = []
for name in chat_models:
    retire = getattr(all_models[name], "time_on_demand_retired", None)
    try:
        try_chat(name)
        callable_chat.append(name)
        print(f"   OK      {name}")
    except oci.exceptions.ServiceError as e:
        print(f"   FAILED  {name:45} {short(e)}   (on-demand retire: {retire})")

# --- B. Rerank models, on-demand, via the SDK ------------------------------
print("\nB. Rerank models (on-demand, via the OCI SDK)\n")
callable_rerank = []
for name in rerank_models:
    try:
        response = client.rerank_text(inference_api.RerankTextDetails(
            input=TEST_QUESTION,
            documents=TEST_DOCS,
            top_n=3,
            compartment_id=compartment,
            serving_mode=inference_api.OnDemandServingMode(model_id=name),
        ))
        best = response.data.document_ranks[0]
        callable_rerank.append(name)
        print(f"   OK      {name:30} best match: doc {best.index} "
              f"(score {best.relevance_score:.2f})")
    except oci.exceptions.ServiceError as e:
        print(f"   FAILED  {name:30} {short(e)}")

# --- C and D: the same things, but from inside the database -----------------
with get_connection() as connection:
    with connection.cursor() as cursor:

        print("\nC. Chat models called FROM THE DATABASE (UTL_TO_GENERATE_TEXT)\n")
        for name in callable_chat:
            params = json.dumps({
                "provider": "ocigenai",
                "credential_name": CREDENTIAL_NAME,
                "url": CHAT_URL,
                "model": name,
                "chatRequest": {"maxTokens": 300},
            })
            try:
                cursor.execute(
                    "select dbms_vector.utl_to_generate_text(:prompt, json(:params)) from dual",
                    prompt=TEST_PROMPT, params=params,
                )
                (answer,) = cursor.fetchone()
                text = " ".join(str(answer or "").split())[:70]
                print(f"   OK      {name:45} \"{text}...\"")
            except Exception as e:  # noqa: BLE001 - we want to see every failure
                print(f"   FAILED  {name:45} {str(e).splitlines()[0][:80]}")

        print("\nD. Reranking FROM THE DATABASE with provider 'ocigenai' (UTL_TO_RERANK)\n")
        for name in callable_rerank:
            params = json.dumps({
                "provider": "ocigenai",
                "credential_name": CREDENTIAL_NAME,
                "url": RERANK_URL,
                "model": name,
                "top_n": 3,
            })
            try:
                cursor.execute(
                    "select json_serialize(dbms_vector.utl_to_rerank("
                    ":question, json(:docs), json(:params))) from dual",
                    question=TEST_QUESTION, docs=json.dumps(TEST_DOCS), params=params,
                )
                (result,) = cursor.fetchone()
                print(f"   OK      {name:30} {str(result)[:90]}")
            except Exception as e:  # noqa: BLE001
                print(f"   FAILED  {name:30} {str(e).splitlines()[0][:90]}")

print("\nDone.")