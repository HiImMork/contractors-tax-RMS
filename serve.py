import logging
import os
from waitress import serve
from route import APP
import db_conn

# Logging. Comment it out to disable logging
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.log")
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

# Configure server here...
if __name__ == "__main__":
    db_conn.init()
    logging.info("Starting on port 1313")
    serve(APP, host="0.0.0.0", port=1313, threads=6)