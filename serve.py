import logging
import os
from waitress import serve
from route import APP
import db_conn

# Logging
""" LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.log")
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s") """

if __name__ == "__main__":
    db_conn.init()
    logging.info("Starting on port 13130")
    serve(APP, host="0.0.0.0", port=13130, threads=6)