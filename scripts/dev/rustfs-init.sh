#!/bin/sh
# Create the diagnosticos bucket on the one RustFS box, turn on versioning
# and Object Lock, then load the three files that already live in this repo.
# This is a local try-out. It does not enable SSE-S3 or KMS.
set -eu

ENDPOINT="${RUSTFS_ENDPOINT:-http://rustfs:9000}"
BUCKET="${RUSTFS_BUCKET:-diagnosticos}"

if aws s3api head-bucket --bucket "$BUCKET" --endpoint-url "$ENDPOINT" >/dev/null 2>&1; then
  echo "Bucket $BUCKET already exists"
else
  aws s3api create-bucket \
    --bucket "$BUCKET" \
    --object-lock-enabled-for-bucket \
    --endpoint-url "$ENDPOINT"
  echo "Bucket $BUCKET created with Object Lock"
fi

aws s3api put-bucket-versioning \
  --bucket "$BUCKET" \
  --versioning-configuration Status=Enabled \
  --endpoint-url "$ENDPOINT"

aws s3api put-object-lock-configuration \
  --bucket "$BUCKET" \
  --object-lock-configuration '{"ObjectLockEnabled":"Enabled"}' \
  --endpoint-url "$ENDPOINT"

put_file() {
  key="$1"
  path="$2"
  aws s3api put-object \
    --bucket "$BUCKET" \
    --key "$key" \
    --body "$path" \
    --endpoint-url "$ENDPOINT" >/dev/null
  echo "Loaded $key"
}

put_file "docs/arquitectura/NutriPlantA_Vista_Logica.jpg" \
  "/seed/docs/arquitectura/NutriPlantA_Vista_Logica.jpg"
put_file "docs/arquitectura/20260515_DAS_nutrIplantA.docx" \
  "/seed/docs/arquitectura/20260515_DAS_nutrIplantA.docx"
put_file "docs/backlog/nutrIplantA_ProductBacklog_v1.0.docx" \
  "/seed/docs/backlog/nutrIplantA_ProductBacklog_v1.0.docx"

echo "Versioning:"
aws s3api get-bucket-versioning --bucket "$BUCKET" --endpoint-url "$ENDPOINT"
echo "Object Lock:"
aws s3api get-object-lock-configuration --bucket "$BUCKET" --endpoint-url "$ENDPOINT"
echo "Objects:"
aws s3api list-objects-v2 --bucket "$BUCKET" --endpoint-url "$ENDPOINT" \
  --query 'Contents[].Key' --output text
echo "Bucket $BUCKET ready"
