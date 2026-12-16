"""
Ask My Blog - Part 4 troubleshooting (round 2)
Try every Cohere embedding model in the region, on-demand, by name AND by
model OCID, and report which ones actually work for this user.

    python diagnose_genai.py
"""

import os

import oci
from dotenv import load_dotenv

from genai_settings import GENAI_HOST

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

mgmt = oci.generative_ai.GenerativeAiClient(config)
client = oci.generative_ai_inference.GenerativeAiInferenceClient(
    config, service_endpoint=f"https://{GENAI_HOST}"
)

models = [
    m for m in mgmt.list_models(compartment_id=compartment).data.items
    if m.display_name.startswith("cohere.embed")
]


def try_embed(model_id):
    details = oci.generative_ai_inference.models.EmbedTextDetails(
        inputs=["every weekday morning"],
        serving_mode=oci.generative_ai_inference.models.OnDemandServingMode(
            model_id=model_id
        ),
        compartment_id=compartment,
        input_type="SEARCH_QUERY",
    )
    try:
        response = client.embed_text(details)
        return f"OK ({len(response.data.embeddings[0])} numbers)"
    except oci.exceptions.ServiceError as e:
        return f"{e.status} - {e.message[:60]}"


print(f"Region: {config['region']}\n")
for m in sorted(models, key=lambda m: m.display_name):
    print(m.display_name)
    print(f"   capabilities:     {m.capabilities}")
    print(f"   on-demand retire: {getattr(m, 'time_on_demand_retired', None)}")
    print(f"   by name:          {try_embed(m.display_name)}")
    print(f"   by model OCID:    {try_embed(m.id)}")
    print()