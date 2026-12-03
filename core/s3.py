import json
import os
from pathlib import Path
import boto3
from botocore.exceptions import ClientError


def _bucket() -> str:
    bucket = (os.getenv("AWS_S3_BUCKET") or os.getenv("S3_BUCKET") or "").strip()
    if not bucket:
        raise ValueError("AWS_S3_BUCKET is not set in environment variables")
    return bucket


def _client():
    region = os.getenv("AWS_REGION", "us-east-1")
    return boto3.client("s3", region_name=region)


def read_json(key: str):
    try:
        resp = _client().get_object(Bucket=_bucket(), Key=key)
        return json.loads(resp["Body"].read().decode("utf-8"))
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return None
        raise


def write_json(key: str, data) -> None:
    body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    _client().put_object(
        Bucket=_bucket(),
        Key=key,
        Body=body,
        ContentType="application/json; charset=utf-8",
    )


def list_keys(prefix: str) -> list[str]:
    keys: list[str] = []
    paginator = _client().get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=_bucket(), Prefix=prefix):
        for obj in page.get("Contents", []):
            keys.append(obj["Key"])
    return keys


def upload(local_path: str, key: str) -> None:
    _client().upload_file(str(local_path), _bucket(), key)


def download(key: str, local_path: str) -> bool:
    try:
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        _client().download_file(_bucket(), key, str(local_path))
        return True
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return False
        raise
