# Ask My Blog - a ready-made OCI Generative AI client for the Python side.
# Uses the same dedicated identity as the database credential (Part 4), read from .env, so there's no separate ~/.oci/config to set up

import os
import oci
from dotenv import load_dotenv
from genai_settings import GENAI_HOST
load_dotenv()

COMPARTMENT_OCID = os.environ["OCI_COMPARTMENT_OCID"]

def get_genai_client():
    config = {
        "user": os.environ["OCI_USER_OCID"],
        "tenancy": os.environ["OCI_TENANCY_OCID"],
        "fingerprint": os.environ["OCI_FINGERPRINT"],
        "key_file": os.path.expanduser(os.environ["OCI_PRIVATE_KEY_FILE"]),
        "region": os.environ.get("OCI_GENAI_REGION", "uk-london-1"),
    }
    oci.config.validate_config(config)
    return oci.generative_ai_inference.GenerativeAiInferenceClient(
        config, service_endpoint=f"https://{GENAI_HOST}"
    )