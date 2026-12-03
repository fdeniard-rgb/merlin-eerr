#!/bin/bash
# ============================================================
#  Merlin DQ — Deploy desde Google Cloud Shell
#  Ejecutar COMPLETO desde la terminal de Cloud Shell
#  console.cloud.google.com → icono >_ arriba a la derecha
#  Desarrollado por Fernando Deniard
# ============================================================

set -e

# ── CONFIGURACIÓN — EDITAR ANTES DE CORRER ────────────────────
PROJECT_ID="merlindataquality"         # ← ID de tu proyecto GCP
REGION="us-central1"
SERVICE_NAME="merlin-eerr"
GCS_BUCKET="${PROJECT_ID}-merlin-datos"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"
GITHUB_REPO="https://github.com/fdeniard-rgb/merlin-eerr.git"

# Variables de entorno para Cloud Run (completar GOOGLE_CLIENT_SECRET)
GOOGLE_CLIENT_ID="303595783907-tqmdk1sdcsgsqli4podruiaroumf6b1d.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET=""    # ← COMPLETAR: GOCSPX-...
ALLOWED_DOMAIN="merlindataquality.com"
SUPERADMIN_EMAIL="fdeniard@merlindataquality.com"
# ─────────────────────────────────────────────────────────────

echo ""
echo "============================================================"
echo "  Merlin DQ — Cloud Shell Deploy"
echo "  Proyecto: ${PROJECT_ID} | Región: ${REGION}"
echo "============================================================"
echo ""

# ── PASO 1: Configurar proyecto ───────────────────────────────
echo "[1/7] Configurando proyecto GCP..."
gcloud config set project "${PROJECT_ID}"

# ── PASO 2: Habilitar APIs ────────────────────────────────────
echo "[2/7] Habilitando APIs necesarias..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  storage.googleapis.com \
  secretmanager.googleapis.com \
  --quiet

# ── PASO 3: Crear bucket GCS para datos/ ─────────────────────
echo "[3/7] Creando bucket GCS para datos persistentes..."
gsutil ls "gs://${GCS_BUCKET}" 2>/dev/null \
  || gsutil mb -l "${REGION}" "gs://${GCS_BUCKET}"

# Crear estructura base en el bucket
gsutil -q cp /dev/null "gs://${GCS_BUCKET}/datos/.keep" 2>/dev/null || true
echo "      Bucket: gs://${GCS_BUCKET}"
echo ""
echo "  ⚠ IMPORTANTE: Subí tu merlin.db y los PDFs al bucket."
echo "  Podés hacerlo desde la consola GCP → Cloud Storage → ${GCS_BUCKET}"
echo "  o con: gsutil -m cp -r datos/ gs://${GCS_BUCKET}/"
echo ""

# ── PASO 4: Clonar código desde GitHub ───────────────────────
echo "[4/7] Clonando código desde GitHub..."
rm -rf /tmp/merlin-deploy
git clone "${GITHUB_REPO}" /tmp/merlin-deploy
cd /tmp/merlin-deploy

# ── PASO 5: Build imagen con Cloud Build ─────────────────────
echo "[5/7] Build Docker via Cloud Build..."
gcloud builds submit \
  --tag "${IMAGE}" \
  --timeout=10m \
  .
echo "      Imagen: ${IMAGE} OK"

# ── PASO 6: Deploy Cloud Run ──────────────────────────────────
echo "[6/7] Desplegando Cloud Run..."

# Primera vez: deploy sin la URL (se genera después)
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
  --add-volume "name=datos-vol,type=cloud-storage,bucket=${GCS_BUCKET}" \
  --add-volume-mount "volume=datos-vol,mount-path=/app/datos" \
  --set-env-vars \
    "GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID},ALLOWED_DOMAIN=${ALLOWED_DOMAIN},SUPERADMIN_EMAIL=${SUPERADMIN_EMAIL}" \
  --quiet

# Obtener URL del servicio
SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" \
  --region="${REGION}" --format='value(status.url)')

# Re-deploy con la URL correcta en las env vars
echo "      URL obtenida: ${SERVICE_URL}"
echo "      Actualizando env vars con URL real..."
gcloud run services update "${SERVICE_NAME}" \
  --region "${REGION}" \
  --update-env-vars \
    "GOOGLE_CLIENT_SECRET=${GOOGLE_CLIENT_SECRET},GOOGLE_REDIRECT_URI=${SERVICE_URL}/auth/callback,PLATFORM_URL=${SERVICE_URL}" \
  --quiet

# ── PASO 7: Configurar acceso IAM ─────────────────────────────
echo "[7/7] Configurando acceso..."
echo ""
echo "El servicio está configurado como --no-allow-unauthenticated."
echo "Para que tu equipo acceda via Google OAuth, el servicio ya está protegido."
echo ""
echo "Para dar acceso a usuarios específicos:"
echo "  gcloud run services add-iam-policy-binding ${SERVICE_NAME} \\"
echo "    --region=${REGION} \\"
echo "    --member='user:EMAIL@merlindataquality.com' \\"
echo "    --role='roles/run.invoker'"
echo ""

# ── RESULTADO ─────────────────────────────────────────────────
echo "============================================================"
echo "  ✓ DEPLOY COMPLETO"
echo ""
echo "  URL: ${SERVICE_URL}/merlin-eerr"
echo ""
echo "  PRÓXIMOS PASOS OBLIGATORIOS:"
echo "  1. Ir a console.cloud.google.com → APIs & Services"
echo "     → Credentials → OAuth 2.0 Client ID"
echo "     → Agregar Authorized Redirect URI:"
echo "     ${SERVICE_URL}/auth/callback"
echo ""
echo "  2. Subir datos al bucket GCS:"
echo "     Desde tu máquina local (con gcloud instalado):"
echo "     gsutil -m cp -r datos/merlin.db gs://${GCS_BUCKET}/datos/"
echo "     gsutil -m cp -r datos/AR/ gs://${GCS_BUCKET}/datos/AR/"
echo "============================================================"
