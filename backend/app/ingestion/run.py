import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pathlib import Path
import yaml
import json
from typing import Any, List
from dotenv import load_dotenv

from langchain_core.documents import Document
from langchain_community.vectorstores.pgvector import PGVector
from langchain_community.embeddings import CacheBackedEmbeddings

from app.core.config import logger
from app.schemas.ingestion_schema import LOADER_DICT
from fastapi.encoders import jsonable_encoder
from app.utils.general_helpers import find_project_root
from app.ingestion.utils.embedding_models import get_embedding_model
from langchain_text_splitters import TokenTextSplitter

from app.init_db import engine
from langchain_community.document_loaders import UnstructuredFileLoader
from unstructured.cleaners.core import clean_extra_whitespace


load_dotenv()

current_script_path = Path(__file__).resolve()
project_root = find_project_root(current_script_path)

ingestion_config_path = project_root / "app" / "config" / "ingestion.yml"

if os.path.exists(ingestion_config_path):
    ingestion_config = yaml.load(open(ingestion_config_path, "r"), Loader=yaml.FullLoader)
else:
    ingestion_config = {}

path_input_folder = project_root.parent / ingestion_config.get(
    "PATH_RAW_PDF", "/data/raw"
)

collection_name = ingestion_config.get("COLLECTION_NAME", "docs")

path_extraction_folder = project_root.parent / ingestion_config.get(
    "PATH_EXTRACTION", "/data/extraction"
)

pdf_parser = ingestion_config.get("PDF_PARSER", "PyPDF")

chunk_size = ingestion_config.get("TOKENIZER_CHUNK_SIZE", 2200)
chunk_overlap = ingestion_config.get("TOKENIZER_CHUNK_OVERLAP", 100)

db_name = os.getenv("DB_NAME", "nexgensupport_db")

DATABASE_HOST = os.getenv("DB_HOST", "localhost")
DATABASE_PORT = os.getenv("DB_PORT", "5432")
DATABASE_USER = os.getenv("DB_USER", "postgres")
DATABASE_PASSWORD = os.getenv("DB_PASS", "postgres")


class PDFExtractionPipeline:
    db: PGVector | None = None

    def __init__(self):
        logger.info("Initializing PDFExtractionPipeline")

        self.pdf_loader = LOADER_DICT.get(pdf_parser)
        self.embedding_model = get_embedding_model()

        self.connection_str = PGVector.connection_string_from_db_params(
            driver="psycopg2",
            host=DATABASE_HOST,
            port=DATABASE_PORT,
            database=db_name,
            user=DATABASE_USER,
            password=DATABASE_PASSWORD,
        )

        logger.debug(f"Connection string: {self.connection_str}")

    def run(self, collection_name: str):
        logger.info(f"Running extraction pipeline for collection: {collection_name}")
        self._load_documents(
            folder_path=path_input_folder, collection_name=collection_name
        )

    def _load_documents(
        self,
        folder_path: str,
        collection_name: str,
    ) -> PGVector:
        text_documents = self._load_docs(folder_path)
        logger.info(f"Loaded {len(text_documents)} documents")

        text_splitter = TokenTextSplitter(
            chunk_size=2200,
            chunk_overlap=100,
        )

        texts = text_splitter.split_documents(text_documents)

        for text in texts:
            text.metadata["type"] = "Text"

        docs = [*texts]

        vector_store = PGVector.from_documents(
            embedding=self.embedding_model,
            collection_name=collection_name,
            documents=docs,
            connection_string=self.connection_str,
            pre_delete_collection=True,
        )

        return vector_store

    def _load_docs(
        self,
        dir_path: str,
    ) -> List[Document]:
        documents = []
        if not os.path.exists(dir_path):
            return documents
        for file_name in os.listdir(dir_path):
            file_extension = os.path.splitext(file_name)[1].lower()

            if file_extension == ".pdf":
                file_path = f"{dir_path}/{file_name}"
                logger.debug(f"Loading {file_name} from {file_path}")
                try:
                    loader = UnstructuredFileLoader(
                        file_path=file_path,
                        strategy="hi_res",
                        post_processors=[clean_extra_whitespace],
                    )

                    file_docs = loader.load()
                    documents.extend(file_docs)

                    json_path = os.path.join(
                        path_extraction_folder, os.path.splitext(file_name)[0] + ".json"
                    )
                    with open(json_path, "w") as json_file:
                        json.dump(jsonable_encoder(file_docs), json_file, indent=4)
                    logger.info(
                        f"{file_name} loaded and saved in JSON format successfully"
                    )
                except Exception as e:
                    logger.error(
                        f"Could not extract text from PDF {file_name}: {repr(e)}"
                    )

        return documents


if __name__ == "__main__":
    logger.info("Starting PDF extraction pipeline")
    pipeline = PDFExtractionPipeline()
    pipeline.run(collection_name)
