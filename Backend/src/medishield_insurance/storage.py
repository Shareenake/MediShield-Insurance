import boto3
from .config import settings

s3 = boto3.client("s3", endpoint_url=settings.s3_endpoint,
                  aws_access_key_id=settings.s3_key,
                  aws_secret_access_key=settings.s3_secret,
                  region_name="us-east-1")

def ensure_bucket():
    if settings.bucket not in [b["Name"] for b in s3.list_buckets()["Buckets"]]:
        s3.create_bucket(Bucket=settings.bucket)

def put(key, fileobj, content_type):
    s3.upload_fileobj(fileobj, settings.bucket, key,
                      ExtraArgs={"ContentType": content_type})