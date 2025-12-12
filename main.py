"""
main.py
---------
Runs the AI PDF File Management pipeline:
Extract → Classify → Organize using parallel processing
"""

import os
import yaml
import pandas as pd
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
import json
import ollama  
import subprocess
import sys
from typing import List, Dict, Any

# Import modules
from text_extracting import extract_text_from_pdf
from file_sorting import organize_file

def install_missing_packages(req_file):
    """Checks for missing packages and installs them automatically."""
    if not os.path.exists(req_file):
        print(f"[ERROR] Requirements file '{req_file}' not found.")
        return
    
    with open(req_file, "r") as f:
        packages = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    for package in packages:
        try:
            import_name = package.split("==")[0].lower()
            __import__(import_name)
        except ImportError:
            print(f"[INFO] '{package}' is missing. Installing...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        except Exception as e:
            print(f"[WARNING] Could not process package '{package}': {e}")

def classify_text(doc_name: str, text: str, model_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Classify text using Ollama model."""
    prompt = model_cfg["prompt_template"] + f"\n\nText:\n{text[:2000]}..." 
    try:
        response = ollama.chat(
            model=model_cfg["name"],
            messages=[{"role": "user", "content": prompt}],
        )
        output_text = response["message"]["content"].strip()
        classification = json.loads(output_text)
        print(f"✅ {doc_name}: Classified")
        return classification
    except Exception as e:
        print(f"❌ Error classifying {doc_name}: {e}")
        return None

def process_pdf(pdf_path: str, max_pages: int, model_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Extract text, classify a single PDF, and return results."""
    filename = os.path.basename(pdf_path)
    try:
        # Extract text
        text, used_ocr = extract_text_from_pdf(pdf_path, max_tokens=max_pages)
        
        if not text.strip():
            print(f"⚠️  {filename}: No text extracted")
            return {
                "filename": filename,
                "pdf_path": pdf_path,
                "classification": None,
                "ocr": used_ocr,
                "status": "Failed - No text",
                "error": "No text could be extracted from PDF"
            }
        
        # Classify text
        classification = classify_text(filename, text, model_cfg)
        
        return {
            "filename": filename,
            "pdf_path": pdf_path,
            "classification": classification,
            "ocr": used_ocr,
            "status": "Success" if classification is not None else "Failed",
            "text_sample": text[:500] if classification is None else ""  # Store sample for debugging
        }
        
    except Exception as e:
        print(f"❌ Error processing {filename}: {e}")
        return {
            "filename": filename,
            "pdf_path": pdf_path,
            "classification": None,
            "ocr": False,
            "status": f"Error: {e}"
        }

def process_pdfs_parallel(pdf_files: List[str], max_pages: int, model_cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Process multiple PDFs in parallel using ProcessPoolExecutor."""
    results = []
    
    # Use available CPU cores (leave 1 free for system)
    cpu_count = max(1, multiprocessing.cpu_count() - 1)
    print(f"📊 Processing {len(pdf_files)} PDFs using {cpu_count} workers...")
    
    with ProcessPoolExecutor(max_workers=cpu_count) as executor:
        # Submit all tasks
        future_to_pdf = {
            executor.submit(process_pdf, pdf, max_pages, model_cfg): pdf 
            for pdf in pdf_files
        }
        
        # Process completed tasks as they finish
        for i, future in enumerate(as_completed(future_to_pdf), 1):
            try:
                result = future.result()
                results.append(result)
                print(f"📈 Progress: {i}/{len(pdf_files)} files processed")
            except Exception as e:
                pdf_path = future_to_pdf[future]
                print(f"❌ Exception processing {os.path.basename(pdf_path)}: {e}")
                results.append({
                    "filename": os.path.basename(pdf_path),
                    "pdf_path": pdf_path,
                    "classification": None,
                    "ocr": False,
                    "status": f"Exception: {e}"
                })
    
    return results

def organize_results(results: List[Dict[str, Any]], output_root: str, config: Dict[str, Any]) -> None:
    """Organize PDF files based on classification results."""
    print("\n" + "="*60)
    print("📦 ORGANIZING FILES")
    print("="*60)
    
    success_count = 0
    fail_count = 0
    
    for result in results:
        filename = result["filename"]
        pdf_path = result["pdf_path"]
        classification = result["classification"]
        
        if classification is None:
            print(f"⚠️  {filename}: No classification available - skipping")
            fail_count += 1
            continue
        
        try:
            # Move file to organized location
            dest_path = organize_file(pdf_path, classification, output_root, log_func=print)
            
            if dest_path:
                success_count += 1
                print(f"✅ {filename}: Organized successfully")
            else:
                fail_count += 1
                print(f"❌ {filename}: Failed to organize")
                
        except Exception as e:
            print(f"❌ {filename}: Error during organization - {e}")
            fail_count += 1
    
    print(f"\n📊 Organization Summary:")
    print(f"   Successfully organized: {success_count} files")
    print(f"   Failed to organize: {fail_count} files")

def save_results_to_csv(results: List[Dict[str, Any]], output_path: str) -> None:
    """Save processing results to CSV file for reference."""
    # Create a simplified version for CSV (remove large text fields)
    simplified_results = []
    for result in results:
        simplified = {
            "filename": result["filename"],
            "status": result["status"],
            "ocr_used": result.get("ocr", False),
            "classification_success": result["classification"] is not None
        }
        
        # Add classification fields if available
        if result["classification"]:
            classification = result["classification"]
            simplified.update({
                "domain": classification.get("domain", ""),
                "document_type": classification.get("document_type", ""),
                "project_name": classification.get("project_name", ""),
                "gtd_category": classification.get("gtd_category", "")
            })
        
        simplified_results.append(simplified)
    
    df = pd.DataFrame(simplified_results)
    df.to_csv(output_path, index=False)
    print(f"\n📄 Processing results saved to: {output_path}")

def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """Load configuration from YAML file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

def main():
    """Main function to run PDF processing pipeline."""
    
    # 1. Ensure required packages are installed
    print("🔧 Checking dependencies...")
    install_missing_packages("requirements.txt")
    
    # 2. Load configuration
    print("📋 Loading configuration...")
    config = load_config()
    paths = config["paths"]
    model_cfg = config["model"]
    
    # 3. Set up paths
    folder_path = paths["raw_data"]
    output_root = paths["output"]
    max_pages = paths.get("max_pages", 4000)
    
    # Create output directory if it doesn't exist
    os.makedirs(output_root, exist_ok=True)
    
    # 4. List PDFs
    print(f"📁 Scanning directory: {folder_path}")
    pdf_files = [
        os.path.join(folder_path, f)
        for f in os.listdir(folder_path)
        if f.lower().endswith(".pdf")
    ]
    
    if not pdf_files:
        print("❌ No PDF files found in the specified directory.")
        return
    
    print(f"📄 Found {len(pdf_files)} PDF files to process")
    
    # 5. Process PDFs in parallel
    print("\n" + "="*60)
    print("🤖 PROCESSING PDFS (Parallel Mode)")
    print("="*60)
    
    results = process_pdfs_parallel(pdf_files, max_pages, model_cfg)
    
    # 6. Analyze results
    successful = sum(1 for r in results if r["status"] == "Success")
    failed = sum(1 for r in results if r["status"] != "Success")
    
    print(f"\n📊 Processing Summary:")
    print(f"   Total files: {len(results)}")
    print(f"   Successfully classified: {successful}")
    print(f"   Failed/Errors: {failed}")
    
    # 7. Organize files based on classification
    if successful > 0:
        organize_results(results, output_root, config)
    else:
        print("⚠️  No files were successfully classified. Skipping organization.")
    
    # 8. Save results for reference
    results_csv = os.path.join(output_root, "processing_results.csv")
    save_results_to_csv(results, results_csv)
    
    print("\n" + "="*60)
    print("✅ PIPELINE COMPLETE")
    print("="*60)

if __name__ == "__main__":
    main()