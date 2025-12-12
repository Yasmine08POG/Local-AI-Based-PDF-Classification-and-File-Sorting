# AI PDF File Management System

A Python-based system that automatically classifies and organizes PDF files using AI (Ollama with Llama models). The system extracts text from PDFs (including scanned documents via OCR), classifies them based on content, and organizes them into a structured folder hierarchy.

## Features

- **Dual Extraction**: Extracts text from both digital PDFs and scanned PDFs (using OCR with Tesseract)
- **AI Classification**: Uses local LLMs via Ollama to classify documents by domain, type, project, and GTD category
- **Parallel Processing**: Processes multiple PDFs simultaneously for faster performance
- **Automatic Organization**: Moves files into organized folder structure based on classification

## Prerequisites

### 1. Install Ollama

**Windows:**
1. Download Ollama from [ollama.com/download](https://ollama.com/download)
2. Run the installer
3. Verify installation by opening Command Prompt and typing:
   ```
   ollama --version
   ```

**macOS:**
```bash
# Install via Homebrew
brew install ollama

# Or download from website
# Visit: https://ollama.com/download
```

**Linux:**
```bash
# Install via curl
curl -fsSL https://ollama.com/install.sh | sh
```

### 2. Pull a Llama Model

After installing Ollama, pull a model (we recommend starting with a smaller one for testing):

```bash
# For a smaller, faster model (recommended for testing):
ollama pull llama2:7b

# For the latest Llama 2 model (larger, better accuracy):
ollama pull llama2:latest

# For the latest Llama 3 model (if available):
ollama pull llama3:latest
```

You can see available models at [ollama.com/library](https://ollama.com/library)

### 4. Install Tesseract OCR (for scanned PDFs)

**Windows:**
1. Download Tesseract installer from [GitHub releases](https://github.com/UB-Mannheim/tesseract/wiki)
2. Run the installer (note the installation path, usually `C:\Program Files\Tesseract-OCR`)
3. Update the path in `text_extracting.py` if needed:
   ```python
   pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
   ```

**macOS:**
```bash
brew install tesseract
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install tesseract-ocr
sudo apt-get install libtesseract-dev
```

## Configuration

### 1. Configure Paths

Edit the `config.yaml` file to set your input and output directories:

```yaml
paths:
  raw_data: "C:/Users/Yasmine/Downloads/PDFs for project"  # ← CHANGE THIS to your PDF folder
  output: "C:/Users/Yasmine/Downloads/PDFs for project/output"  # ← CHANGE THIS to desired output folder
```

### 2. Configure Model Settings

In the same `config.yaml`, you can adjust the model settings:

```yaml
model:
  provider: "ollama"
  name: "llama2:latest"  # ← Change to match your downloaded model
  max_tokens: 3500
  prompt_template: |
    # ... (customize prompt if needed)
```

Available model names (must match what you pulled with Ollama):
- `"llama2:7b"` - Smaller, faster
- `"llama2:13b"` - Medium
- `"llama2:70b"` - Largest, most accurate but slower
- `"llama2:latest"` - Latest version (default)
- `"llama3:latest"` - Llama 3 if available

## Quick Start Guide

### Step 1: Prepare Your Files

1. Create a folder for your PDFs (e.g., `C:/Documents/PDFs_to_organize`)
2. Copy all PDF files you want to organize into this folder
3. Update `config.yaml` with this path:
   ```yaml
   paths:
     raw_data: "C:/Documents/PDFs_to_organize"
     output: "C:/Documents/PDFs_to_organize/organized"
   ```

### Step 2: Start Ollama Server

Before running the script, ensure Ollama is running:

```bash
# In a terminal/command prompt, start Ollama:
ollama serve

# Keep this terminal open while running the script
```

Alternatively, on Windows, Ollama usually runs as a background service after installation.

### Step 3: Run the Pipeline

```bash
python main.py
```

The system will:
1. Scan the input folder for PDFs
2. Extract text from each PDF (using OCR for scanned documents)
3. Send text to Ollama for classification
4. Move files to organized folder structure based on classification

## Folder Structure After Organization

Files will be organized into a hierarchical structure:

```
output/
├── Academics/
│   ├── Assignment/
│   │   ├── Next_Actions/
│   │   │   └── math_assignment_v2.pdf
│   │   ├── Projects/
│   │   └── Reference/
│   └── Notes/
│       └── lecture_notes_biology.pdf
├── Work/
│   ├── Report/
│   │   └── quarterly_report_2024.pdf
│   └── Invoice/
│       └── invoice_client_xyz.pdf
├── Personal/
│   └── Receipt/
│       └── amazon_purchase_receipt.pdf
└── processing_results.csv
```

## License

This project is for personal and educational use.