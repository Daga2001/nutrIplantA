#!/bin/sh
# Load the existing repo files into diagnosticos and turn on the
# free one-box features that were proven on chrislusf/seaweedfs 4.50.
set -eu

ENDPOINT="${SEAWEEDFS_S3_ENDPOINT:-http://seaweedfs:8333}"
BUCKET="${SEAWEEDFS_BUCKET:-diagnosticos}"

i=0
until aws --endpoint-url "$ENDPOINT" s3api list-buckets >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -gt 30 ]; then
    echo "S3 endpoint did not answer: $ENDPOINT" >&2
    exit 1
  fi
  sleep 2
done

if aws --endpoint-url "$ENDPOINT" s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1; then
  echo "bucket $BUCKET already exists"
else
  aws --endpoint-url "$ENDPOINT" s3api create-bucket \
    --bucket "$BUCKET" \
    --object-lock-enabled-for-bucket
fi

aws --endpoint-url "$ENDPOINT" s3api put-bucket-versioning \
  --bucket "$BUCKET" \
  --versioning-configuration Status=Enabled

aws --endpoint-url "$ENDPOINT" s3api put-object-lock-configuration \
  --bucket "$BUCKET" \
  --object-lock-configuration file:///object-lock.json

aws --endpoint-url "$ENDPOINT" s3api put-bucket-encryption \
  --bucket "$BUCKET" \
  --server-side-encryption-configuration file:///encryption.json

aws --endpoint-url "$ENDPOINT" s3api put-bucket-policy \
  --bucket "$BUCKET" \
  --policy file:///policy.json

aws --endpoint-url "$ENDPOINT" s3 cp \
  /seed/NutriPlantA_Vista_Logica.jpg \
  "s3://$BUCKET/NutriPlantA_Vista_Logica.jpg"
aws --endpoint-url "$ENDPOINT" s3 cp \
  /seed/20260515_DAS_nutrIplantA.docx \
  "s3://$BUCKET/20260515_DAS_nutrIplantA.docx"
aws --endpoint-url "$ENDPOINT" s3 cp \
  /seed/nutrIplantA_ProductBacklog_v1.0.docx \
  "s3://$BUCKET/nutrIplantA_ProductBacklog_v1.0.docx"

aws --endpoint-url "$ENDPOINT" s3api list-objects-v2 \
  --bucket "$BUCKET" \
  --query 'Contents[].Key' \
  --output text

echo "diagnosticos listo"
