# Ask My Blog - Part 5, Step 1 (follow-up)
# One more, fairer test of reranking from inside the database

# diagnose_answering.py got "ORA-40587: invalid JSON type", which could mean "OCI Generative AI isn't supported" OR "the call wasn't shaped quite right"
# This mirrors Oracle's documented example  (a PL/SQL block, documents as a JSON array of strings) and tries both packages, printing the FULL error.

import json
import oracledb
from db import get_connection
from genai_settings import CREDENTIAL_NAME, RERANK_URL

MODEL = "cohere.rerank-v4.0-fast"   # the only rerank model callable on-demand in London
QUESTION = "How do I schedule an integration to run on weekdays?"
DOCS = [
    "Step 7 - Click on Integrations. Step 8 - Click on Create.",
    "Use BYDAY=MO,TU,WE,TH,FR in the iCal expression to run only on weekdays.",
    "PL/SQL cursors act as a pointer to the results of a query.",
]

PARAMS = json.dumps({
    "provider": "ocigenai",
    "credential_name": CREDENTIAL_NAME,
    "url": RERANK_URL,
    "model": MODEL,
    "return_documents": False,
    "top_n": 3,
})

with get_connection() as connection:
    with connection.cursor() as cursor:
        for package in ("dbms_vector", "dbms_vector_chain"):
            print(f"\n{package}.utl_to_rerank  (provider: ocigenai, model: {MODEL})")
            out = cursor.var(oracledb.DB_TYPE_CLOB)
            try:
                cursor.execute(
                    f"""
                    declare
                        result json;
                    begin
                        result := {package}.utl_to_rerank(
                                      :question, json(:docs), json(:params));
                        :out := json_serialize(result returning clob pretty);
                    end;
                    """,
                    question=QUESTION, docs=json.dumps(DOCS),
                    params=PARAMS, out=out,
                )
                print("   OK:")
                print(out.getvalue().read() if out.getvalue() else "   (empty result)")
            except oracledb.DatabaseError as error:
                print("   FAILED - full error:")
                for line in str(error).splitlines():
                    print(f"     {line}")