import io
import tempfile
from pathlib import Path

from flask import request, send_file

from app.ai_cutline_export import export_dh1036


def _uploaded_file(field: str, suffix: str):
    uploaded = request.files.get(field)
    if uploaded is None or not uploaded.filename:
        raise ValueError(f"请选择 {suffix.upper()} 文件")
    if Path(uploaded.filename.replace("\\", "/")).suffix.lower() != suffix:
        raise ValueError(f"{suffix.upper()} 文件扩展名必须是 {suffix}")
    return uploaded


def register_ai_cutline_export(app, data_root):
    temporary_root = Path(data_root) / "local_data" / "ai-cutline"
    temporary_root.mkdir(parents=True, exist_ok=True)

    @app.post("/api/ai-cutline/export")
    def ai_cutline_export():
        ai = _uploaded_file("ai", ".ai")
        psd = _uploaded_file("psd", ".psd")
        source_name = Path(psd.filename.replace("\\", "/")).stem or "cutline"
        with tempfile.TemporaryDirectory(dir=temporary_root) as folder_name:
            folder = Path(folder_name)
            ai_path, psd_path, output_path = folder / "source.ai", folder / "source.psd", folder / "output.psd"
            ai.save(ai_path)
            psd.save(psd_path)
            export_dh1036(ai_path, psd_path, output_path)
            payload = output_path.read_bytes()
        return send_file(io.BytesIO(payload), mimetype="image/vnd.adobe.photoshop", as_attachment=True,
                         download_name=f"{source_name}-ai-cutline.psd")

