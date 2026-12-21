# Ask My Blog - shared OCI Generative AI settings.
# Everything that talks to OCI Generative AI (from Python or from inside the database) gets its model, endpoint and credential name from here, so changing model or region later is a one-line edit

import json
import os
from dotenv import load_dotenv

load_dotenv()

# Name of the credential stored inside the database (see setup_genai_credential.py)
CREDENTIAL_NAME = "OCI_GENAI_CRED"

# UK South (London) - change if your region is different
GENAI_REGION = os.environ.get("OCI_GENAI_REGION", "uk-london-1")
GENAI_HOST = f"inference.generativeai.{GENAI_REGION}.oci.oraclecloud.com"

# Cohere Embed Multilingual 3: on-demand in London, 1,024 numbers per embedding
EMBED_MODEL = "cohere.embed-v4.0"
EMBED_DIMENSIONS = 1536
EMBED_URL = f"https://{GENAI_HOST}/20231130/actions/embedText"

CHAT_URL = f"https://{GENAI_HOST}/20231130/actions/chat"
RERANK_URL = f"https://{GENAI_HOST}/20231130/actions/rerankText"

# Chosen in Part 5, Step 1 - the ones that are actually callable on-demand in London
# CHAT_MODEL = "cohere.command-a-03-2025"
# chosen in part 8 after model comparison, for the final version of the app
CHAT_MODEL = "meta.llama-4-scout-17b-16e-instruct"
RERANK_MODEL = "cohere.rerank-v4.0-fast"

def embed_params():
    # The JSON that DBMS_VECTOR.UTL_TO_EMBEDDING(S) needs to call OCI Generative AI

    return json.dumps({
        "provider": "ocigenai",
        "credential_name": CREDENTIAL_NAME,
        "url": EMBED_URL,
        "model": EMBED_MODEL,
    })
