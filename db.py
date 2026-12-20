# Ask My Blog - Part 3, Step 3
# Part 3: connect to Oracle AI Database 26ai over TLS, without a wallet
# Part 6: on the server, the password comes from OCI Vault instead of a file.
# Where the password comes from:
#  - If DB_PASSWORD_SECRET_OCID is set -> fetch it from OCI Vault (the server)
#  - Otherwise                         -> use DB_PASSWORD from .env (my Mac)
# Test the connection from the root of the repo using the following command: python db.py

import os
from functools import lru_cache
import oracledb
from dotenv import load_dotenv

load_dotenv()

@lru_cache(maxsize=1)  # fetch from Vault once per run, not on every connection
def get_db_password():
    secret_ocid = os.environ.get("DB_PASSWORD_SECRET_OCID")
    if secret_ocid:
        from vault import read_secret   # only needed on the server
        return read_secret(secret_ocid)
    return os.environ["DB_PASSWORD"]

def get_connection():
    # Open a connection to the database. Other scripts import this
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=get_db_password(),
        dsn=os.environ["DB_DSN"],  # the TLS connection string from the OCI console
    )

if __name__ == "__main__":
    source = "OCI Vault" if os.environ.get("DB_PASSWORD_SECRET_OCID") else ".env"
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "select user, sys_context('USERENV', 'SERVICE_NAME') from dual"
            )
            db_user, service = cursor.fetchone()

        print("Connected!")
        print(f"  Database version: {connection.version}")
        print(f"  Connected as:     {db_user}")
        print(f"  Service:          {service}")
        print(f"  Password from:    {source}")