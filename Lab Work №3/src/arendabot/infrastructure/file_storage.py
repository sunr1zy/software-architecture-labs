# загрузка файлов в S3 (Yandex Object Storage)
from __future__ import annotations

import aioboto3


class S3FileStorage:
    def __init__(self, session: aioboto3.Session, bucket: str, endpoint_url: str):
        self._session = session
        self._bucket = bucket
        self._endpoint = endpoint_url

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        async with self._session.client("s3", endpoint_url=self._endpoint) as s3:
            await s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ServerSideEncryption="aws:kms",  # NFR-03: шифрование на стороне сервера
            )
        return key
