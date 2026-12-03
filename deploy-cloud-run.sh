#!/bin/bash
# ============================================================
#  Merlin DQ — Deploy a Google Cloud Run
#  Desarrollado por Fernando Deniard
# ============================================================
# Requisitos:
#   - gcloud CLI instalado y autenticado (gcloud auth login)
#   - Docker instalado y corriendo
#   - Proyecto GCP seleccionado (gcloud config set project <PROJECT_ID>)
# ============================================================

set -e

PROJECT_ID="merlindataquality"        # ← tu proyecto GCP
REGION="us-central1"                  # ← región preferida
SERVICE_NAME="merlin-eerr"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"
GCS_BUCKET="${PROJECT_ID}-merlin-datos"  # bucket para datos/ y merlin.db

echo ""
echo "============================================================"
echo "  Merlin DQ — Deploy Cloud Run"
echo "  Proyecto: ${PROJECT_ID}"
echo "  Región:   ${REGION}"
echo "  Imagen:   ${IMAGE}"
echo "============================================================"
echo ""

# ── PASO 1: Crear bucket GCS (si no existe) ──────────────────
echo "[1/5] Verificando bucket GCS..."
gsutil ls "gs://${GCS_BUCKET}" 2>/dev/null || \
  gsutil mb -l ${REGION} "gs://${GCS_BUCKET}"
echo "      gs://${GCS_BUCKET} OK"

# ── PASO 2: Subir datos/ al bucket ───────────────────────────
echo "[2/5] Sincronizando datos/ al bucket (excluye certs y fernet.key)..."
gsutil -m rsync -r -x "certs/|fernet\.key" ./datos "gs://${GCS_BUCKET}/datos"
echo "      Sync OK"

# ── PASO 3: Build imagen Docker ──────────────────────────────
echo "[3/5] Build imagen Docker..."
gcloud builds submit --tag "${IMAGE}" .
echo "      Imagen: ${IMAGE} OK"

# ── PASO 4: Deploy Cloud Run ─────────────────────────────────
echo "[4/5] Desplegando en Cloud Run..."
gcloud run deploy "${SERVICE_NAME}" \
  --image "${IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --execution-environment gen2 \
  --memory 1Gi \
  --cpu 1 \
  --min-instances 1 \
  --max-instances 1 \
  --port 8080 \
  --no-allow-unauthenticated \
  --add-volume name=datos-vol,type=cloud-storage,bucket="${GCS_BUCKET}" \
  --add-volume-mount volume=datos-vol,mount-path=/app/datos \
  --set-env-vars \
    GOOGLE_REDIRECT_URI="https://${SERVICE_NAME}-$(gcloud run services describe ${SERVICE_NAME} --region=${REGION} --format='value(status.url)' 2>/dev/null | sed 's|https://||')/auth/callback",\
    PLATFORM_URL="https://$(gcloud run services describe ${SERVICE_NAME} --region=${REGION} --format='value(status.url)' 2>/dev/null | sed 's|https://||')",\
    ALLOWED_DOMAIN="merlindataquality.com",\
    SUPERADMIN_EMAIL="fdeniard@merlindataquality.com"

echo ""
echo "[5/5] Deploy completo."
SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" \
  --region="${REGION}" --format='value(status.url)')
echo ""
echo "============================================================"
echo "  URL: ${SERVICE_URL}/merlin-eerr"
echo "============================================================"
echo ""
echo "IMPORTANTE — Próximos pasos:"
echo "  1. Agregar la URL de OAuth redirect en Google Cloud Console:"
echo "     ${SERVICE_URL}/auth/callback"
echo "  2. Configurar SMTP_PASSWORD como Secret si querés emails."
echo "  3. Para acceso: gcloud run services add-iam-policy-binding"
echo "     (o habilitá --allow-unauthenticated si es público)"
echo ""
