import datetime
import logging
import os

import azure.functions as fap
from azure.storage.blob import BlobServiceClient
import datetime
import logging
import os

import azure.functions as func
from azure.storage.blob import BlobServiceClient

app = func.FunctionApp()

CONTAINER_NAME = "fichiers-api"


@app.timer_trigger(
    schedule="0 */30 * * * *",
    arg_name="myTimer",
    run_on_startup=True,
    use_monitor=False,
)
def clean_blob_storage(myTimer: func.TimerRequest) -> None:
    logging.info("Début du nettoyage du Storage Account...")

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        logging.error("La variable AZURE_STORAGE_CONNECTION_STRING n'est pas définie.")
        return

    max_age_minutes = int(os.getenv("MAX_AGE_MINUTES", "5"))
    now = datetime.datetime.now(datetime.timezone.utc)
    threshold = now - datetime.timedelta(minutes=max_age_minutes)

    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(CONTAINER_NAME)

    if not container_client.exists():
        logging.warning("Le conteneur '%s' n'existe pas, rien à nettoyer.", CONTAINER_NAME)
        return

    deleted = 0
    for blob in container_client.list_blobs():
        created = blob.creation_time or blob.last_modified
        if created is None:
            continue

        if created < threshold:
            container_client.delete_blob(blob.name)
            deleted += 1
            logging.info("Supprimé : %s (créé le %s)", blob.name, created)

    logging.info(
        "Nettoyage terminé. %d fichier(s) de plus de %d min supprimé(s).",
        deleted,
        max_age_minutes,
    )
app = fap.FunctionApp()

CONTAINER_NAME = "fichiers-api"

MAX_AGE_MINUTES = int(os.getenv("MAX_AGE_MINUTES", "5"))


@app.timer_trigger(
    schedule="0 */30 * * * *",
    arg_name="myTimer",
    run_on_startup=True,
    use_monitor=False,
)
def clean_blob_storage(myTimer: fap.TimerRequest) -> None:
    logging.info("Début du nettoyage du Storage Account...")

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        logging.error("AZURE_STORAGE_CONNECTION_STRING n'est pas définie. Nettoyage annulé.")
        return

    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(CONTAINER_NAME)

    if not container_client.exists():
        logging.info("Le conteneur '%s' n'existe pas encore. Rien à nettoyer.", CONTAINER_NAME)
        return

    now = datetime.datetime.now(datetime.timezone.utc)
    limite = now - datetime.timedelta(minutes=MAX_AGE_MINUTES)

    supprimes = 0
    conserves = 0

    for blob in container_client.list_blobs():
        last_modified = blob.last_modified
        if last_modified is None:
            continue

        if last_modified < limite:
            container_client.delete_blob(blob.name)
            supprimes += 1
            logging.info("Supprimé : %s (modifié le %s)", blob.name, last_modified.isoformat())
        else:
            conserves += 1

    logging.info(
        "Nettoyage terminé. %d fichier(s) supprimé(s), %d conservé(s) (seuil : %d min).",
        supprimes,
        conserves,
        MAX_AGE_MINUTES,
    )