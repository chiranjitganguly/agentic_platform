"""Tests for platform_sdk.MinIOClient against a real MinIO instance.

These exercise the client this service depends on directly (upload,
download, presigned URLs, stat, batch delete) since it was rewritten
to offload every call via asyncio.to_thread as part of this service's
build -- the previous version's async def methods called the
synchronous minio SDK directly without offloading, which blocks the
event loop under real network latency.
"""

import httpx
import pytest


@pytest.mark.asyncio
async def test_upload_stream_and_download_stream_roundtrip(minio_client):
    content = b"hello from a test"
    await minio_client.upload_stream("roundtrip.txt", content, content_type="text/plain")

    downloaded = await minio_client.download_stream("roundtrip.txt")
    assert downloaded == content


@pytest.mark.asyncio
async def test_object_exists(minio_client):
    await minio_client.upload_stream("exists.txt", b"x")
    assert await minio_client.object_exists("exists.txt") is True
    assert await minio_client.object_exists("does-not-exist.txt") is False


@pytest.mark.asyncio
async def test_stat_object_reports_correct_size_and_content_type(minio_client):
    content = b"twelve bytes"
    await minio_client.upload_stream("stat-me.bin", content, content_type="application/custom")

    stat = await minio_client.stat_object("stat-me.bin")
    assert stat.size == len(content)
    assert stat.content_type == "application/custom"


@pytest.mark.asyncio
async def test_presigned_download_url_is_independently_usable(minio_client):
    content = b"downloadable via presigned url"
    await minio_client.upload_stream("presigned-download.txt", content)

    url = await minio_client.presigned_download_url("presigned-download.txt", expires_seconds=60)

    async with httpx.AsyncClient() as http:
        resp = await http.get(url)
    assert resp.status_code == 200
    assert resp.content == content


@pytest.mark.asyncio
async def test_presigned_upload_url_is_independently_usable(minio_client):
    url = await minio_client.presigned_upload_url("presigned-upload.txt", expires_seconds=60)

    async with httpx.AsyncClient() as http:
        resp = await http.put(url, content=b"uploaded directly")
    assert resp.status_code == 200

    downloaded = await minio_client.download_stream("presigned-upload.txt")
    assert downloaded == b"uploaded directly"


@pytest.mark.asyncio
async def test_delete_file_removes_object(minio_client):
    await minio_client.upload_stream("to-delete.txt", b"x")
    await minio_client.delete_file("to-delete.txt")
    assert await minio_client.object_exists("to-delete.txt") is False


@pytest.mark.asyncio
async def test_delete_files_batch_removes_all(minio_client):
    await minio_client.upload_stream("batch-1.txt", b"a")
    await minio_client.upload_stream("batch-2.txt", b"b")
    await minio_client.upload_stream("keep.txt", b"c")

    await minio_client.delete_files(["batch-1.txt", "batch-2.txt"])

    remaining = await minio_client.list_objects()
    assert set(remaining) == {"keep.txt"}


@pytest.mark.asyncio
async def test_list_objects_with_prefix(minio_client):
    await minio_client.upload_stream("reports/a.txt", b"a")
    await minio_client.upload_stream("reports/b.txt", b"b")
    await minio_client.upload_stream("other/c.txt", b"c")

    reports = await minio_client.list_objects(prefix="reports/")
    assert set(reports) == {"reports/a.txt", "reports/b.txt"}
