#!/usr/bin/env bash

set -euo pipefail
# Turn on xtrace so every command and its expanded args are printed
set -x

# Indicate the environment to use resource principal as the authentication method
export OCI_CLI_AUTH=resource_principal

# 1) Dump the entire environment (for debugging)
echo "=== ENV AT START ===" >&2
env


# 1) Setting SECRET_OCID variable 
SECRET_OCID="ocid1.vaultsecret.oc1.eu-frankfurt-1.amaaaaaapuwvdqyaqfysymgmq22o33lhywifaxv7womenkmsncmcqjr6l4oa" 

# 2) Check that SECRET_OCID really made it in
if [ -z "${SECRET_OCID:-}" ]; then
  echo "❌ SECRET_OCID is empty!  Did you pass -e SECRET_OCID=… to docker run?" >&2
  exit 1
fi
echo "Using SECRET_OCID=$SECRET_OCID" >&2


# 3) Fetch the Base64‐encoded secret bundle content
VAULT_PAYLOAD=$( \
  oci secrets secret-bundle get \
    --secret-id "$SECRET_OCID" \
    --query 'data."secret-bundle-content"."content"' \
    --raw-output \
) || { 
  echo "❌ OCI CLI call failed:" >&2
  echo "$VAULT_PAYLOAD" >&2 
  exit 1
}

echo "🔍 Raw VAULT_PAYLOAD (base64) = '$VAULT_PAYLOAD'" >&2


# 4) If necessary, pad the string so its length is a multiple of 4
len=${#VAULT_PAYLOAD}
mod=$(( len % 4 ))
if [ $mod -ne 0 ]; then
  pad=$((4 - mod))
  echo "⚙️  Padding Base64 string with $pad '=' character(s)" >&2
  VAULT_PAYLOAD="${VAULT_PAYLOAD}$(printf '=%.0s' $(seq 1 $pad))"
  echo "🔍 Padded VAULT_PAYLOAD = '$VAULT_PAYLOAD'" >&2
fi


# 5) Decode and export
export DB_PASSWORD=$( printf '%s' "$VAULT_PAYLOAD" | base64 -d ) \
  || { echo "❌ base64 decode failed" >&2; exit 1; }

echo "✅ DB_PASSWORD set (length = ${#DB_PASSWORD})" >&2


# This line is to test in the terminal the output of the secret we are obtaining (no need to run in this script)
#oci secrets secret-bundle get --secret-id "ocid1.vaultsecret.oc1.eu-frankfurt-1.amaaaaaapuwvdqyaqfysymgmq22o33lhywifaxv7womenkmsncmcqjr6l4oa" --query 'data."secret-bundle-content"."content"' --raw-output  | base64 --decode


exec streamlit run assistant_ui_langgraph.py \
     --server.port 8501 \
     --server.address 0.0.0.0
