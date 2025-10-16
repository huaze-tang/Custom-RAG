"""
Author: Luigi Saetta
Date created: 2024-04-27
Date last modified: 2024-04-30
Python Version: 3.11

Usage: contains the functions to split in chunks and create the index
"""

import re
from datetime import datetime
from collections import defaultdict
import json
from langchain.schema import Document
from langchain_community.document_loaders import PyPDFLoader
from langchain_unstructured import UnstructuredLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from pathlib import Path


from utils import get_console_logger, remove_path_from_ref
from config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    COMPARTMENT_ID,
    NAMESPACE_ID,
)

import os
import time
import requests

from oci.config import from_file
from oci.ai_speech import AIServiceSpeechClient
from oci.ai_speech.models import (
    CreateTranscriptionJobDetails,
    OutputLocation,
    TranscriptionModelDetails,
    ObjectListInlineInputLocation,
    ObjectLocation,
    ObjectListFileInputLocation
)
from oci.object_storage import ObjectStorageClient


logger = get_console_logger()


def sanitize_display_name(name: str, max_length: int = 100) -> str:
    # 1) Replace any character that isn’t A–Z, a–z, 0–9, dash or underscore with underscore
    clean = re.sub(r'[^A-Za-z0-9_-]', '_', name)

    # 2) Collapse consecutive underscores/dashes (optional)
    clean = re.sub(r'[_-]+', '_', clean)

    # 3) Strip leading/trailing underscores or dashes
    clean = clean.strip('_-')

    # 4) Truncate to max_length (OCI displayName max is 100 chars)
    if len(clean) > max_length:
        clean = clean[:max_length]

    # 5) Fallback if we ended up empty
    return clean or "transcription_job"


def get_chunk_header(file_path):
    """
    Generate an header for the chunk.
    """
    doc_name = remove_path_from_ref(file_path)
    # split to remove the extension
    doc_title = doc_name.split(".")[0]

    return f"# Doc. title: {doc_title}\n", doc_name


def get_recursive_text_splitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    """
    return a recursive text splitter
    """
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )
    return text_splitter


def load_and_split_pdf(book_path, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    """
    Loads and splits a PDF document into chunks using a recursive character text splitter.

    Args:
        book_path (str): The file path of the PDF document.
        chunk_size (int): Size of each text chunk.
        chunk_overlap (int): Overlap between chunks.

    Returns:
        List[Document]: A list of LangChain Document objects with metadata.
    """
    text_splitter = get_recursive_text_splitter(chunk_size, chunk_overlap)

    loader = PyPDFLoader(file_path=book_path)

    docs = loader.load_and_split(text_splitter=text_splitter)

    chunk_header = ""

    if len(docs) > 0:
        chunk_header, _ = get_chunk_header(book_path)

    # remove path from source and reduce the metadata (16/03/2025)
    for doc in docs:
        # add more context to the chunk
        doc.page_content = chunk_header + doc.page_content
        doc.metadata = {
            "source": remove_path_from_ref(book_path),
            "page_label": doc.metadata.get("page_label", ""),
        }

    logger.info("Successfully loaded and split %d chunks from %s", len(docs), book_path)

    return docs


def load_and_split_docx(file_path, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    """
    Loads and splits a docx document into chunks using a recursive character text splitter.

    Args:
        file_path (str): The file path of the document.
        chunk_size (int): Size of each text chunk.
        chunk_overlap (int): Overlap between chunks.

    Returns:
        List[Document]: A list of LangChain Document objects with metadata.
    """
    loader = UnstructuredLoader(file_path)
    docs = loader.load()

    # Raggruppa per numero di pagina (o altro metadato)
    grouped_text = defaultdict(list)

    chunk_header = ""
    doc_name = ""

    if len(docs) > 0:
        chunk_header, doc_name = get_chunk_header(file_path)

    for doc in docs:
        # fallback to 0 if not available
        page = doc.metadata.get("page_number", 0)
        grouped_text[page].append(doc.page_content)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )

    final_chunks = []

    # Per ogni pagina (o gruppo), unisci il testo e splitta
    for page, texts in grouped_text.items():
        full_text = "\n".join(texts)
        splits = splitter.split_text(full_text)

        for chunk in splits:
            final_chunks.append(
                Document(
                    # add more context
                    page_content=chunk_header + chunk,
                    metadata={
                        "source": doc_name,
                        "page_label": str(page),
                    },
                )
            )

    logger.info("Successfully loaded and split %d chunks from %s", len(docs), file_path)

    return final_chunks



def load_and_split_audio(
    file_path: str,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP
) -> list[Document]:
    """
    1) Submit an OCI Speech-to-Text job on the MP3/WAV at `file_path`.
    2) Poll until completion.
    3) Fetch the TEXT transcript.
    4) Chunk the transcript via RecursiveCharacterTextSplitter.
    """
    # 1. Authenticate & start job
    config = from_file()  # or leave blank for instance_principal
    client = AIServiceSpeechClient(config)
    object_storage_client = ObjectStorageClient(config)

    display_name = f"""transcribe-{remove_path_from_ref(file_path)}"""
    
    filename_without_ext = Path(display_name).with_suffix('')

    clean_display_name = sanitize_display_name(display_name)

    with open(file_path, "rb") as audio_file:

        put_object_response = object_storage_client.put_object(
            namespace_name=NAMESPACE_ID,
            bucket_name="input_audio",
            object_name=clean_display_name,
            put_object_body=audio_file)


    details = CreateTranscriptionJobDetails(
        compartment_id=COMPARTMENT_ID,
        display_name=clean_display_name,
        input_location=ObjectListInlineInputLocation(
            location_type="OBJECT_LIST_INLINE_INPUT_LOCATION",
            object_locations=[ObjectLocation(
                namespace_name=NAMESPACE_ID,
                bucket_name="input_audio",
                object_names=[clean_display_name])]),
        description=f"""This is the transcription of {clean_display_name} for a RAG application""",
        output_location=OutputLocation(
            namespace_name=NAMESPACE_ID,
            bucket_name="output_audio",
            prefix="audio"),
        model_details=TranscriptionModelDetails(
            model_type="WHISPER_MEDIUM",
            language_code="fr")
    )
    
    job = client.create_transcription_job(details)
    
    job_id = job.data.id
    logger.info("Started transcription job %s for %s", job_id, file_path)
    
    
    # 2. Poll until done
    while True:
        job_data = client.get_transcription_job(job_id).data
        state = job_data.lifecycle_state.lower()
        if state in ("succeeded", "failed"):
            break
        time.sleep(5)

    if state != "succeeded":
        logger.error("Transcription job failed (%s): %s", state, job_data)
        return []

    # 3. Identifying the transcription task to download the JSON output
    list_transcription_tasks_response = client.list_transcription_tasks(
        transcription_job_id=job_id) 
    
    get_transcription_task_response = client.get_transcription_task(
    transcription_job_id=job_id,
    transcription_task_id=list_transcription_tasks_response.data.items[0].id
    )
    
    task_output_location = get_transcription_task_response.data.output_location.object_names[0]
    
    # 4. Downloading the JSON output
    get_transcription_response = object_storage_client.get_object(
        namespace_name=NAMESPACE_ID,
        bucket_name="output_audio",
        object_name=task_output_location
        )
    
    transcript_json = json.loads(str(get_transcription_response.data.text))
    transcript = str(transcript_json["transcriptions"][0]["transcription"])
    
    # 5. Storing the transcription in a plain file for backup purposes
    dir_path = os.path.dirname(file_path)  
    filename = clean_display_name+".txt"
    transcript_file_path = os.path.join(dir_path, filename)
    with open(transcript_file_path, "w", encoding="utf-8") as transcription_file:
        transcription_file.write(transcript)
    
    
    with open(transcript_file_path, "rb") as transcription_file:
        put_object_response = object_storage_client.put_object(
            namespace_name=NAMESPACE_ID,
            bucket_name="output_audio",
            object_name=filename,
            put_object_body=transcription_file,
            content_type="text/plain; charset=utf-8"
            )
    
    logger.info("Stored transcription file for %s", transcript_file_path)   

    # 6. Chunk the text
    text_splitter = get_recursive_text_splitter(chunk_size, chunk_overlap)
    # create a single Document to feed into the splitter
    raw_doc = Document(
        page_content=transcript,
        metadata={
            "source": remove_path_from_ref(file_path),
            "page_label": ""
        }
    )
    chunks = text_splitter.split_documents([raw_doc])

    logger.info(
        "Transcribed & split into %d chunks from %s",
        len(chunks),
        file_path
    )
    return chunks