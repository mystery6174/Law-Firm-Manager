import mimetypes
import os
import requests


def get_supabase_config():
    """Return Supabase storage configuration from environment variables."""
    url = (os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
    key = (os.environ.get('SUPABASE_SERVICE_KEY') or '').strip()
    bucket = (os.environ.get('SUPABASE_BUCKET') or 'law-firm-files').strip()
    return url, key, bucket


def is_cloud_storage_enabled():
    """Return True when Supabase Storage credentials are configured."""
    url, key, _ = get_supabase_config()
    return bool(url and key)


def _auth_headers(key, content_type=None):
    headers = {
        'Authorization': f'Bearer {key}',
        'apikey': key,
    }
    if content_type:
        headers['Content-Type'] = content_type
    return headers


def save_uploaded_file(file_storage, object_path, local_path):
    """Upload a Werkzeug FileStorage object to Supabase Storage or save locally."""
    url, key, bucket = get_supabase_config()
    if url and key:
        file_storage.stream.seek(0)
        data = file_storage.read()
        content_type = (
            file_storage.mimetype
            or mimetypes.guess_type(object_path)[0]
            or 'application/octet-stream'
        )
        headers = _auth_headers(key, content_type)
        headers['x-upsert'] = 'true'
        endpoint = f"{url}/storage/v1/object/{bucket}/{object_path.lstrip('/')}"
        resp = requests.post(endpoint, headers=headers, data=data, timeout=30)
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Cloud storage upload failed ({resp.status_code}): {resp.text}")
        return

    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    file_storage.save(local_path)


def fetch_cloud_file(object_path):
    """Download file bytes and MIME type from Supabase Storage. Returns (bytes, mimetype)."""
    url, key, bucket = get_supabase_config()
    if not (url and key):
        return None, None

    endpoint = f"{url}/storage/v1/object/{bucket}/{object_path.lstrip('/')}"
    resp = requests.get(endpoint, headers=_auth_headers(key), timeout=30)
    if resp.status_code == 404:
        return None, None
    if resp.status_code != 200:
        raise RuntimeError(f"Cloud storage fetch failed ({resp.status_code}): {resp.text}")

    content_type = (
        resp.headers.get('Content-Type')
        or mimetypes.guess_type(object_path)[0]
        or 'application/octet-stream'
    )
    return resp.content, content_type


def delete_stored_file(object_path, local_path=None):
    """Delete a file from Supabase Storage or local disk."""
    url, key, bucket = get_supabase_config()
    if url and key:
        endpoint = f"{url}/storage/v1/object/{bucket}/{object_path.lstrip('/')}"
        requests.delete(endpoint, headers=_auth_headers(key), timeout=15)
        return

    if local_path and os.path.exists(local_path):
        os.remove(local_path)
