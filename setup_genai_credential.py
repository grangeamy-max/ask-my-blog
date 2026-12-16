# Ask My Blog - Part 4, Step 1
# Store the OCI API key as a credential inside the database, then test that the database can create an embedding by calling OCI Generative AI.
# The private key is read from a local file and sent straight to the database - it is never pasted into a worksheet or saved in the repo.

# Run from the root of the repo (safe to re-run - it replaces the credential) using the following command: python setup_genai_credential.py

import json
import os
from pathlib import Path
from db import get_connection
from genai_settings import CREDENTIAL_NAME, EMBED_MODEL, embed_params


def read_private_key():
    """
    Read the PEM file and keep just the key itself: only the lines BETWEEN
    -----BEGIN ...----- and -----END ...-----.

    (Keys downloaded from the OCI console have an extra "OCI_API_KEY" line
    after the END line, which must not end up inside the key.)
    """
    pem = Path(os.environ["OCI_PRIVATE_KEY_FILE"]).expanduser().read_text()
    key_lines = []
    inside = False
    for line in pem.splitlines():
        line = line.strip()
        if line.startswith("-----BEGIN"):
            inside = True
        elif line.startswith("-----END"):
            break
        elif inside and line:
            key_lines.append(line)
    if not key_lines:
        raise ValueError("No private key found between BEGIN and END lines")
    return "".join(key_lines)


def main():
    credential = {
        "user_ocid": os.environ["OCI_USER_OCID"],
        "tenancy_ocid": os.environ["OCI_TENANCY_OCID"],
        "compartment_ocid": os.environ["OCI_COMPARTMENT_OCID"],
        "fingerprint": os.environ["OCI_FINGERPRINT"],
        "private_key": read_private_key(),
    }

    with get_connection() as connection:
        with connection.cursor() as cursor:
            # Remove any old version first, so the script can be re-run
            cursor.execute(
                """
                begin
                    dbms_vector.drop_credential(:name);
                exception
                    when others then null;  -- it didn't exist yet: fine
                end;
                """,
                name=CREDENTIAL_NAME,
            )

            cursor.execute(
                """
                begin
                    dbms_vector.create_credential(
                        credential_name => :name,
                        params          => json(:params)
                    );
                end;
                """,
                name=CREDENTIAL_NAME,
                params=json.dumps(credential),
            )
            print(f"Credential {CREDENTIAL_NAME} created")

            # The real test: ask the database to create an embedding
            print(f"Asking the database to embed a test phrase with {EMBED_MODEL}...")
            cursor.execute(
                "select dbms_vector.utl_to_embedding(:text, json(:params)) from dual",
                text="every weekday morning",
                params=embed_params(),
            )
            (vector,) = cursor.fetchone()

    print(f"Success! Got an embedding with {len(vector)} numbers.")
    print("First five:", [round(x, 4) for x in list(vector)[:5]])


if __name__ == "__main__":
    main()
