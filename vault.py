# Ask My Blog - Part 6, Step 4
# Read secrets from OCI Vault, using the server's identity
# No key file is involved: the server proves who it is as an "instance principal" (it's a member of the ask-my-blog-server dynamic group), and an IAM policy allows that group to read secrets in the ask-my-blog compartment

import base64
import oci

def instance_signer():
    # The server's  identity - only works when running on the OCI instance
    return oci.auth.signers.InstancePrincipalsSecurityTokenSigner()

def read_secret(secret_ocid):
    # Fetch the current version of a secret from OCI Vault, as text
    signer = instance_signer()
    client = oci.secrets.SecretsClient(config={"region": signer.region}, signer=signer)
    bundle = client.get_secret_bundle(secret_id=secret_ocid).data
    # Vault returns the secret's content base64-encoded
    return base64.b64decode(bundle.secret_bundle_content.content).decode("utf-8")

if __name__ == "__main__":
    # Quick check from the server using python vault.py
    import os
    from dotenv import load_dotenv

    load_dotenv()
    password = read_secret(os.environ["DB_PASSWORD_SECRET_OCID"])
    # Never print the secret itself - the length is enough to prove it worked
    print(f"Read the database password from Vault: {len(password)} characters")