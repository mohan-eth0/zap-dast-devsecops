#!/bin/bash
set -e

TARGET_URL="${1:?Usage: ./scan-any-app.sh <TARGET_URL> [--openapi <URL|FILE>] [--postman <URL|FILE>] [--seed <FILE>]}"
shift

export TARGET_URL
export OPENAPI_URL=""
export OPENAPI_FILE=""
export POSTMAN_URL=""
export POSTMAN_FILE=""
export ENABLE_OPENAPI="false"
export ENABLE_POSTMAN="false"
export ENABLE_SEED_FILE="false"

DOCKER_VOLUMES=()
SEED_MOUNT="/dev/null"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --openapi)
      ENABLE_OPENAPI="true"
      if [[ "$2" =~ ^https?:// ]]; then
        OPENAPI_URL="$2"
      else
        OPENAPI_FILE="/zap/wrk/openapi-spec.json"
        DOCKER_VOLUMES+=(-v "$(realpath "$2"):$OPENAPI_FILE:ro")
      fi
      shift 2
      ;;
    --postman)
      ENABLE_POSTMAN="true"
      if [[ "$2" =~ ^https?:// ]]; then
        POSTMAN_URL="$2"
      else
        POSTMAN_FILE="/zap/wrk/postman-collection.json"
        DOCKER_VOLUMES+=(-v "$(realpath "$2"):$POSTMAN_FILE:ro")
      fi
      shift 2
      ;;
    --seed)
      ENABLE_SEED_FILE="true"
      DOCKER_VOLUMES+=(-v "$(realpath "$2"):/zap/wrk/api_endpoints.txt:ro")
      shift 2
      ;;
    *)
      echo "❌ Unknown option: $1"
      exit 1
      ;;
  esac
done

mkdir -p scans/reports

# Render literal booleans into a temporary plan file so ZAP's YAML parser accepts them
envsubst '${TARGET_URL} ${OPENAPI_URL} ${OPENAPI_FILE} ${POSTMAN_URL} ${POSTMAN_FILE} ${ENABLE_OPENAPI} ${ENABLE_POSTMAN} ${ENABLE_SEED_FILE}' \
  < zap-full-plan.yaml > /tmp/zap-rendered-plan.yaml

echo "[*] Target: $TARGET_URL"
echo "[*] OpenAPI Enabled: $ENABLE_OPENAPI | Postman Enabled: $ENABLE_POSTMAN | Seed File Enabled: $ENABLE_SEED_FILE"

docker run --rm --network host \
  --memory=2600m \
  --shm-size=512m \
  -v "/tmp/zap-rendered-plan.yaml:/zap/wrk/zap-full-plan.yaml:ro" \
  -v "$(pwd)/scans/reports:/zap/wrk/:rw" \
  "${DOCKER_VOLUMES[@]}" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -host 127.0.0.1 -port 8095 -Xmx1536m -autorun /zap/wrk/zap-full-plan.yaml
