# -*- coding: utf-8 -*-
from enum import Enum
from typing import Any

from langchain_community.document_loaders import (
    PyMuPDFLoader,
    PyPDFLoader,
    UnstructuredMarkdownLoader,
    UnstructuredPDFLoader,
)


class PDFParserEnum(Enum):
    PyMuPDF = "PyMuPDF"
    PyPDF = "PyPDF"
    Unstructured = "Unstructured"


class MDParserEnum(Enum):
    MDUnstructured = "MDUnstructured"


LOADER_DICT: dict[str, Any] = {
    PDFParserEnum.PyPDF.name: PyPDFLoader,
    PDFParserEnum.PyMuPDF.name: PyMuPDFLoader,
    PDFParserEnum.Unstructured.name: UnstructuredPDFLoader,
    MDParserEnum.MDUnstructured.name: UnstructuredMarkdownLoader,
}
