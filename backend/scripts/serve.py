"""Start the server that frontend/ talks to.

python scripts/serve.py              the real agent, with the model in .env. Uses API credit
python scripts/serve.py --practice   prepared answers for the example company. Free, no model
"""
import argparse

import uvicorn

from fineprint import config
from fineprint.api.server import create_app

parser = argparse.ArgumentParser()
parser.add_argument("--practice", action="store_true", help="use prepared answers, no model")
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()

if args.practice:
    print("Practice mode: prepared answers, no model is used.")
else:
    print(f"Every review uses {config.LLM_MODEL} on {config.LLM_PROVIDER}.")
uvicorn.run(create_app(practice=args.practice), host="127.0.0.1", port=args.port, access_log=False)
