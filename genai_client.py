# Ask My Blog - a ready-made OCI Generative AI client for the Python side.
# How it signs in:
#  - OCI_AUTH=instance_principal -> the server's own identity (Part 6, no key file)
#  - otherwise                   -> the API key from .env (my Mac, Parts 4-5)

import os
import oci
from dotenv import load_dotenv
from genai_settings import GENAI_HOST

load_dotenv()

COMPARTMENT_OCID = os.environ["OCI_COMPARTMENT_OCID"]

def get_genai_client():
    endpoint = f"https://{GENAI_HOST}"

    if os.environ.get("OCI_AUTH") == "instance_principal":
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        return oci.generative_ai_inference.GenerativeAiInferenceClient(
            config={"region": signer.region}, signer=signer, service_endpoint=endpoint
        )

    config = {
        "user": os.environ["OCI_USER_OCID"],
        "tenancy": os.environ["OCI_TENANCY_OCID"],
        "fingerprint": os.environ["OCI_FINGERPRINT"],
        "key_file": os.path.expanduser(os.environ["OCI_PRIVATE_KEY_FILE"]),
        "region": os.environ.get("OCI_GENAI_REGION", "uk-london-1"),
    }
    oci.config.validate_config(config)
    return oci.generative_ai_inference.GenerativeAiInferenceClient(
        config, service_endpoint=endpoint
    )