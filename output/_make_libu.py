"""Write page-service PSD results for 里布拼版 into 工具制作."""
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

SERVICE = "http://127.0.0.1:8765"
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"e:\Nine_Cats_document\裁片测试\里布拼版")


def service_request(url, data, headers, timeout=600):
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def import_psd(source_file):
    boundary = uuid.uuid4().hex
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="piece.psd"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    status, body = service_request(
        SERVICE + "/api/psd/import",
        head + source_file.read_bytes() + tail,
        {"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    payload = json.loads(body.decode("utf-8"))
    if status != 200:
        raise RuntimeError(payload.get("error") or f"HTTP {status}")
    payload.pop("image", None)
    return payload


def export_psd(source_id, pieces):
    body = json.dumps({"psd_source_id": source_id, "pieces": pieces}, ensure_ascii=False).encode("utf-8")
    status, data = service_request(SERVICE + "/api/psd", body, {"Content-Type": "application/json"})
    if status != 200:
        message = data.decode("utf-8", errors="replace")
        try:
            message = json.loads(message).get("error") or message
        except json.JSONDecodeError:
            pass
        raise RuntimeError(message)
    return data


def piece_names(regions):
    names = set()
    pieces = []
    for region in regions:
        base = region.get("name") or "裁片"
        name = base
        number = 2
        while name in names:
            name = f"{base} {number}"
            number += 1
        names.add(name)
        pieces.append({"name": name, "paths": region["paths"], "sourceLayerIndex": region["layer_index"]})
    return pieces


def output_path(source_file):
    parts = [("工具制作" if part == "未制作" else part) for part in source_file.parts]
    if "未制作" not in source_file.parts:
        return source_file.parent / "工具制作" / source_file.name
    return Path(*parts)


def main():
    files = sorted(path for path in SOURCE.iterdir() if path.is_file() and path.suffix.lower() == ".psd")
    for source_file in files:
        dest = output_path(source_file)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            imported = import_psd(source_file)
            pieces = piece_names(imported.get("regions") or [])
            if not pieces:
                print(json.dumps({"file": source_file.name, "saved": None, "pieces": 0, "error": "没有生成裁片"}, ensure_ascii=False), flush=True)
                continue
            payload = export_psd(imported["source_id"], pieces)
            dest.write_bytes(payload)
            print(json.dumps({
                "file": source_file.name,
                "saved": str(dest),
                "bytes": dest.stat().st_size,
                "pieces": len(pieces),
                "work_size": [imported.get("width"), imported.get("height")],
                "original_size": imported.get("original_size"),
                "skipped": imported.get("skipped_layers") or [],
                "error": None,
            }, ensure_ascii=False), flush=True)
        except Exception as exc:
            print(json.dumps({"file": source_file.name, "saved": None, "error": str(exc) or type(exc).__name__}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
