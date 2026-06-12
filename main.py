import os
from html import escape
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from azure.storage.blob import BlobServiceClient
from fastapi.responses import HTMLResponse, RedirectResponse

load_dotenv(dotenv_path=Path(__file__).with_name(".env"))

app = FastAPI(title="API Fichiers Azure")

CONTAINER_NAME = "fichiers-api"


def get_container_client(create_if_missing: bool = False):
    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        raise HTTPException(
            status_code=500,
            detail="La variable d'environnement AZURE_STORAGE_CONNECTION_STRING n'est pas définie.",
        )

    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(CONTAINER_NAME)

    if create_if_missing and not container_client.exists():
        container_client.create_container()

    return container_client


def upload_to_blob(file: UploadFile) -> dict:
    if file is None or not file.filename:
        raise HTTPException(status_code=400, detail="Aucun fichier fourni.")

    container_client = get_container_client(create_if_missing=True)
    blob_client = container_client.get_blob_client(file.filename)
    blob_client.upload_blob(file.file, overwrite=True)

    return {"filename": file.filename, "status": "uploaded"}


def delete_blob(filename: str) -> dict:
    if not filename:
        raise HTTPException(status_code=400, detail="Nom de fichier manquant.")

    container_client = get_container_client()
    blob_client = container_client.get_blob_client(filename)

    if not blob_client.exists():
        raise HTTPException(status_code=404, detail=f"Le fichier '{filename}' est introuvable.")

    blob_client.delete_blob()
    return {"filename": filename, "status": "deleted"}


@app.get("/", response_class=HTMLResponse)
def upload_page(status: str = "", filename: str = "") -> str:
    message = ""
    if status == "uploaded" and filename:
        message = f'<div class="alert ok">Fichier « {escape(filename)} » envoyé avec succès.</div>'
    elif status == "deleted" and filename:
        message = f'<div class="alert ok">Fichier « {escape(filename)} » supprimé.</div>'

    page = """<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>API Fichiers Azure</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      max-width: 720px; margin: 40px auto; padding: 0 16px; color: #1f2937;
    }
    h1 { font-size: 1.5rem; }
    .card {
      border: 1px solid #e5e7eb; border-radius: 12px;
      padding: 20px; margin-bottom: 20px; background: #fff;
    }
    .row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
    button {
      cursor: pointer; border: none; border-radius: 8px;
      padding: 8px 14px; font-size: .9rem; background: #2563eb; color: #fff;
    }
    button.secondary { background: #6b7280; }
    button.danger { background: #dc2626; }
    button:hover { opacity: .9; }
    ul { list-style: none; padding: 0; margin: 0; }
    li {
      display: flex; justify-content: space-between; align-items: center;
      padding: 10px 4px; border-bottom: 1px solid #f3f4f6;
    }
    li:last-child { border-bottom: none; }
    .alert { padding: 10px 14px; border-radius: 8px; margin-bottom: 16px; }
    .alert.ok { background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; }
    .empty { color: #9ca3af; font-style: italic; }
    code { background: #f3f4f6; padding: 1px 6px; border-radius: 4px; }
  </style>
</head>
<body>
  <h1>API Fichiers Azure</h1>
  <p>Conteneur : <code>fichiers-api</code></p>

  <!--MESSAGE-->

  <div class="card">
    <h2>Déposer un fichier</h2>
    <div class="row">
      <input type="file" id="fileInput">
      <button onclick="uploadFile()">Envoyer</button>
    </div>
  </div>

  <div class="card">
    <div class="row" style="justify-content: space-between;">
      <h2 style="margin:0;">Fichiers</h2>
      <button class="secondary" onclick="loadFiles()">Rafraîchir</button>
    </div>
    <ul id="fileList"><li class="empty">Chargement…</li></ul>
  </div>

  <script>
    async function loadFiles() {
      const list = document.getElementById("fileList");
      try {
        const res = await fetch("/files");
        const data = await res.json();
        const files = data.files || [];
        if (files.length === 0) {
          list.innerHTML = '<li class="empty">Aucun fichier.</li>';
          return;
        }
        list.innerHTML = "";
        files.forEach(name => {
          const li = document.createElement("li");
          const span = document.createElement("span");
          span.textContent = name;
          const btn = document.createElement("button");
          btn.className = "danger";
          btn.textContent = "Supprimer";
          btn.onclick = () => removeFile(name);
          li.appendChild(span);
          li.appendChild(btn);
          list.appendChild(li);
        });
      } catch (e) {
        list.innerHTML = '<li class="empty">Erreur de chargement.</li>';
      }
    }

    async function uploadFile() {
      const input = document.getElementById("fileInput");
      if (!input.files.length) { alert("Choisissez un fichier."); return; }
      const fd = new FormData();
      fd.append("file", input.files[0]);
      const res = await fetch("/upload", { method: "POST", body: fd });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        alert("Échec : " + (err.detail || res.status));
        return;
      }
      input.value = "";
      loadFiles();
    }

    async function removeFile(name) {
      if (!confirm("Supprimer « " + name + " » ?")) return;
      const res = await fetch("/remove?filename=" + encodeURIComponent(name), { method: "DELETE" });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        alert("Échec : " + (err.detail || res.status));
        return;
      }
      loadFiles();
    }

    loadFiles();
  </script>
</body>
</html>"""

    return page.replace("<!--MESSAGE-->", message)


@app.post("/")
def upload_from_root(file: UploadFile = File(...)):
    result = upload_to_blob(file)
    return RedirectResponse(
        url=f"/?status=uploaded&filename={result['filename']}",
        status_code=303,
    )


@app.get("/files")
def list_files() -> dict:
    container_client = get_container_client(create_if_missing=True)
    files = [blob.name for blob in container_client.list_blobs()]
    return {"files": files}


@app.post("/delete")
def delete_from_root(filename: str = Form(...)):
    delete_blob(filename)
    return RedirectResponse(
        url=f"/?status=deleted&filename={filename}",
        status_code=303,
    )


@app.post("/upload")
def upload_file(file: UploadFile = File(...)) -> dict:
    return upload_to_blob(file)


@app.delete("/remove")
def remove_file(filename: str) -> dict:
    return delete_blob(filename)