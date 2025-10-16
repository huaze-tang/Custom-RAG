"""
File name: config_private.py
Author: Luigi Saetta
Date last modified: 2025-03-31
Python Version: 3.11

Description:
    All the security and private configs here.

Usage:
    Import this module into other scripts to use its functions.
    Example:
      from config_private import ...


License:
    This code is released under the MIT License.

Notes:
    This is a part of a demo showing how to implement an advanced
    RAG solution as a LangGraph agent.

Warnings:
    This module is in development, may change in future versions.
"""

import os

# Oracle Vector Store
VECTOR_DB_USER = "VICTOR_DEMO_LUIGI"
VECTOR_DB_PWD = os.environ.get("DB_PASSWORD")
#VECTOR_WALLET_PWD = "Wallet Password"
#VECTOR_DSN = "(description= (retry_count=20)(retry_delay=3)(address=(protocol=tcps)(port=1521)(host=adb.eu-frankfurt-1.oraclecloud.com))(connect_data=(service_name=g79ce8fb7d75861_bgu6gj5xt49l2fmw_medium.adb.oraclecloud.com))(security=(ssl_server_dn_match=yes)))"
VECTOR_DSN = "(description= (retry_count=20)(retry_delay=3)(address=(protocol=tcps)(port=1521)(host=vydlxytx.adb.eu-frankfurt-1.oraclecloud.com))(connect_data=(service_name=g79ce8fb7d75861_bgu6gj5xt49l2fmw_medium.adb.oraclecloud.com))(security=(ssl_server_dn_match=no)))"
VECTOR_DSN = "(description= (retry_count=20)(retry_delay=3)(address=(protocol=tcps)(port=1521)(host=adb.eu-frankfurt-1.oraclecloud.com))(connect_data=(service_name=g79ce8fb7d75861_bgu6gj5xt49l2fmw_medium.adb.oraclecloud.com))(security=(ssl_server_dn_match=yes)))"
#VECTOR_WALLET_DIR = "Wallet directory"


# Variable checking
if not VECTOR_DB_PWD:
    raise RuntimeError("Missing DB_PASSWORD environment variable")


# CONNECT_ARGS for using DB wallet
#CONNECT_ARGS = {
#    "user": VECTOR_DB_USER,
#    "password": VECTOR_DB_PWD,
#    "dsn": VECTOR_DSN,
#    "config_dir": VECTOR_WALLET_DIR,
#    "wallet_location": VECTOR_WALLET_DIR,
#    "wallet_password": VECTOR_WALLET_PWD,
#}


CONNECT_ARGS = {
    "user": VECTOR_DB_USER,
    "password": VECTOR_DB_PWD,
    "dsn": VECTOR_DSN,
}


# integration with APM
APM_PUBLIC_KEY = "123456789PM"
