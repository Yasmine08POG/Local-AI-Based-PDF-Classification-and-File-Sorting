import os
import json
import pandas as pd
from PyPDF2 import PdfReader
import pytesseract
from pdf2image import convert_from_path

# (Optional) Only needed on Windows if tesseract is not in PATH
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def extract_text_from_pdf(pdf_path, max_tokens=4000):
    text = ""
    used_ocr = False

    try:
        reader = PdfReader(pdf_path)
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if len(text) + len(page_text) > max_tokens:
                text += page_text[:max_tokens - len(text)]
                break
            text += page_text
    except Exception as e:
        print(f"Error reading {pdf_path}: {e}")

    # If no text found, try OCR (for scanned PDFs)
    if not text.strip():
        used_ocr = True
        print(f"OCR processing for scanned file: {pdf_path}")
        try:
            images = convert_from_path(pdf_path)
            for image in images:
                page_text = pytesseract.image_to_string(image)
                if len(text) + len(page_text) > max_tokens:
                    text += page_text[:max_tokens - len(text)]
                    break
                text += page_text
        except Exception as e:
            print(f"OCR failed for {pdf_path}: {e}")

    return text.strip(), used_ocr


def is_ocr_pdf(pdf_path):
    try:
        reader = PdfReader(pdf_path)
        first_page = reader.pages[0]
        if first_page.extract_text():
            return False   # regular text PDF
        else:
            return True    # scanned/OCR PDF
    except:
        return True  # If PyPDF2 fails, assume scanned


