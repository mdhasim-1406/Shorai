"""
LinkedIn PDF ingestion endpoint for extracting and parsing resume data.
Implements asynchronou@router.post("/linkedin", operation_id="upload_linkedin_resume")
async def upload_linkedin_resume(file: UploadFile = File(...)):file processing with PyMuPDF for text extraction.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
import fitz  # PyMuPDF
import re
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/upload", tags=["ingestion"])


def parse_linkedin_text(text: str) -> Dict[str, Any]:
    """
    Parse LinkedIn PDF text into structured data sections.
    
    Args:
        text: Raw text extracted from PDF
        
    Returns:
        Dictionary with parsed sections: experience, education, skills
    """
    sections = {
        "experience": [],
        "education": [],
        "skills": [],
        "summary": "",
        "contact": {}
    }
    
    lines = text.splitlines()
    current_section = None
    current_item = []
    
    # Keywords to identify sections
    experience_keywords = ["experience", "work", "employment", "professional", "career"]
    education_keywords = ["education", "degree", "university", "college", "school"]
    skills_keywords = ["skills", "technical", "competencies", "technologies"]
    
    for line in lines:
        line_lower = line.strip().lower()
        
        # Skip empty lines
        if not line.strip():
            if current_item and current_section:
                sections[current_section].append(" ".join(current_item))
                current_item = []
            continue
            
        # Detect section headers
        if any(keyword in line_lower for keyword in experience_keywords):
            if current_item and current_section:
                sections[current_section].append(" ".join(current_item))
            current_section = "experience"
            current_item = []
            continue
        elif any(keyword in line_lower for keyword in education_keywords):
            if current_item and current_section:
                sections[current_section].append(" ".join(current_item))
            current_section = "education"
            current_item = []
            continue
        elif any(keyword in line_lower for keyword in skills_keywords):
            if current_item and current_section:
                sections[current_section].append(" ".join(current_item))
            current_section = "skills"
            current_item = []
            continue
            
        # Add content to current section
        if current_section and line.strip():
            current_item.append(line.strip())
    
    # Add final item
    if current_item and current_section:
        sections[current_section].append(" ".join(current_item))
    
    # Extract contact information from the beginning of the document
    first_100_lines = lines[:100]
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    phone_pattern = r'[\+]?[1-9]?[0-9]{7,15}'
    
    for line in first_100_lines:
        email_match = re.search(email_pattern, line)
        if email_match:
            sections["contact"]["email"] = email_match.group()
            
        phone_match = re.search(phone_pattern, line)
        if phone_match:
            sections["contact"]["phone"] = phone_match.group()
    
    return sections


@router.post("/linkedin")
async def upload_linkedin_pdf(file: UploadFile = File(...)):
    """
    Upload and parse LinkedIn PDF to extract structured resume data.
    
    Args:
        file: PDF file upload
        
    Returns:
        JSON object with raw text and parsed sections
        
    Raises:
        HTTPException: If file is not PDF or processing fails
    """
    try:
        # Validate file type
        if not file.content_type or file.content_type != "application/pdf":
            raise HTTPException(
                status_code=400, 
                detail="File must be a PDF. Received: " + str(file.content_type)
            )
        
        # Read PDF content
        pdf_bytes = await file.read()
        
        if not pdf_bytes:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        logger.info(f"Processing LinkedIn PDF: {file.filename}, size: {len(pdf_bytes)} bytes")
        
        # Extract text using PyMuPDF
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text = ""
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text += page.get_text()
        
        doc.close()
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="PDF contains no extractable text")
        
        # Parse the extracted text
        parsed_data = parse_linkedin_text(text)
        
        logger.info(f"Successfully parsed LinkedIn PDF with {len(parsed_data['experience'])} experience items, "
                   f"{len(parsed_data['education'])} education items, "
                   f"{len(parsed_data['skills'])} skill items")
        
        return {
            "filename": file.filename,
            "raw_text": text,
            "parsed": parsed_data,
            "stats": {
                "total_characters": len(text),
                "experience_items": len(parsed_data["experience"]),
                "education_items": len(parsed_data["education"]),
                "skills_items": len(parsed_data["skills"])
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing LinkedIn PDF: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to process PDF: {str(e)}"
        )
