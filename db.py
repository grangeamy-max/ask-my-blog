# Ask My Blog - Part 3, Step 3
# Connect to Oracle AI Database 26ai (Autonomous) without a wallet, using TLS
# Settings come from a .env file (never committed to GitHub): DB_USER, DB_PASSWORD, DB_DSN

# Test the connection from the root of the repo using the following command: python db.py

import os
import oracledb
from dotenv import load_dotenv

# Read DB_USER, DB_PASSWORD and DB_DSN from the .env file into the environment
load_dotenv()

def get_connection():
    # Open a connection to the database. Other scripts import this function to get a connection to the database.
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=os.environ["DB_DSN"],  # the TLS connection string from the OCI console
    )

if __name__ == "__main__":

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