import os
import PyPDF2
from docx import Document
from pptx import Presentation
from typing import Dict, Optional
from werkzeug.utils import secure_filename
from app.logger_config import get_logger, get_error_logger

logger = get_logger(__name__)
error_logger = get_error_logger()

class ResumeParser:
    """Parse resumes from various file formats"""
    
    @staticmethod
    def allowed_file(filename: str, allowed_extensions: set) -> bool:
        """Check if file extension is allowed"""
        result = '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in allowed_extensions
        if not result:
            logger.debug(f"File extension check failed: {filename}")
        return result
    
    @staticmethod
    def extract_text_from_pdf(file_path: str) -> Optional[str]:
        """Extract text from PDF file"""
        try:
            logger.debug(f"Extracting text from PDF: {file_path}")
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                num_pages = len(pdf_reader.pages)
                logger.debug(f"PDF has {num_pages} page(s)")
                
                for page_num, page in enumerate(pdf_reader.pages, 1):
                    page_text = page.extract_text()
                    text += page_text + "\n"
                    logger.debug(f"Extracted text from page {page_num}/{num_pages} | Length: {len(page_text)}")
            
            extracted_length = len(text.strip())
            logger.info(f"PDF text extraction completed | Total length: {extracted_length} characters")
            return text.strip()
        except Exception as e:
            logger.exception(f"Error reading PDF {file_path}: {str(e)}")
            error_logger.exception(f"PDF extraction error: {file_path} | Error: {str(e)}")
            raise Exception(f"Error reading PDF: {str(e)}")
    
    @staticmethod
    def extract_text_from_docx(file_path: str) -> Optional[str]:
        """Extract text from DOCX file"""
        try:
            logger.debug(f"Extracting text from DOCX: {file_path}")
            doc = Document(file_path)
            paragraphs = [paragraph.text for paragraph in doc.paragraphs]
            text = "\n".join(paragraphs)
            extracted_length = len(text.strip())
            logger.info(f"DOCX text extraction completed | Paragraphs: {len(paragraphs)} | Total length: {extracted_length} characters")
            return text.strip()
        except Exception as e:
            logger.exception(f"Error reading DOCX {file_path}: {str(e)}")
            error_logger.exception(f"DOCX extraction error: {file_path} | Error: {str(e)}")
            raise Exception(f"Error reading DOCX: {str(e)}")
    
    @staticmethod
    def extract_text_from_txt(file_path: str) -> Optional[str]:
        """Extract text from TXT file"""
        try:
            logger.debug(f"Extracting text from TXT: {file_path}")
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                text = file.read()
            extracted_length = len(text.strip())
            logger.info(f"TXT text extraction completed | Total length: {extracted_length} characters")
            return text.strip()
        except Exception as e:
            logger.exception(f"Error reading TXT {file_path}: {str(e)}")
            error_logger.exception(f"TXT extraction error: {file_path} | Error: {str(e)}")
            raise Exception(f"Error reading TXT: {str(e)}")
    
    @staticmethod
    def extract_text_from_pptx(file_path: str) -> Optional[str]:
        """Extract text from PPTX file"""
        try:
            logger.debug(f"Extracting text from PPTX: {file_path}")
            prs = Presentation(file_path)
            text_parts = []
            
            for slide_num, slide in enumerate(prs.slides, 1):
                slide_text = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text:
                        slide_text.append(shape.text)
                    # Also check for tables
                    if shape.has_table:
                        for row in shape.table.rows:
                            row_text = []
                            for cell in row.cells:
                                if cell.text:
                                    row_text.append(cell.text)
                            if row_text:
                                slide_text.append(" | ".join(row_text))
                
                if slide_text:
                    text_parts.append("\n".join(slide_text))
                    logger.debug(f"Extracted text from slide {slide_num}/{len(prs.slides)}")
            
            text = "\n\n".join(text_parts)
            extracted_length = len(text.strip())
            logger.info(f"PPTX text extraction completed | Slides: {len(prs.slides)} | Total length: {extracted_length} characters")
            return text.strip()
        except Exception as e:
            logger.exception(f"Error reading PPTX {file_path}: {str(e)}")
            error_logger.exception(f"PPTX extraction error: {file_path} | Error: {str(e)}")
            raise Exception(f"Error reading PPTX: {str(e)}")
    
    @staticmethod
    def extract_text(file_path: str, filename: str) -> Optional[str]:
        """
        Extract text from resume file based on extension
        
        Args:
            file_path: Path to the file
            filename: Original filename
            
        Returns:
            Extracted text or None
        """
        extension = filename.rsplit('.', 1)[1].lower()
        logger.debug(f"Determining extraction method for file: {filename} | Extension: {extension}")
        
        if extension == 'pdf':
            return ResumeParser.extract_text_from_pdf(file_path)
        elif extension == 'docx':
            return ResumeParser.extract_text_from_docx(file_path)
        elif extension == 'doc':
            # Try to read as DOCX first, fallback to text
            logger.debug(f"Attempting DOCX extraction for .doc file: {filename}")
            try:
                return ResumeParser.extract_text_from_docx(file_path)
            except Exception as e:
                logger.warning(f"DOCX extraction failed for .doc file, trying TXT: {filename} | Error: {str(e)}")
                return ResumeParser.extract_text_from_txt(file_path)
        elif extension == 'txt':
            return ResumeParser.extract_text_from_txt(file_path)
        elif extension == 'pptx':
            return ResumeParser.extract_text_from_pptx(file_path)
        else:
            error_msg = f"Unsupported file format: {extension}"
            logger.error(f"Unsupported file format: {extension} for file: {filename}")
            error_logger.error(f"Unsupported file format: {extension} | File: {filename}")
            raise ValueError(error_msg)
    
    @staticmethod
    def parse_resume(file_path: str, filename: str) -> Dict[str, any]:
        """
        Parse a resume file and extract text
        
        Args:
            file_path: Path to the uploaded file
            filename: Original filename
            
        Returns:
            Dictionary with filename and extracted text
        """
        logger.info(f"Starting resume parsing: {filename}")
        try:
            text = ResumeParser.extract_text(file_path, filename)
            
            if not text or len(text.strip()) < 10:
                error_msg = "Resume appears to be empty or unreadable"
                logger.warning(f"Resume parsing failed: {filename} | Reason: Empty or unreadable")
                error_logger.warning(f"Resume parsing failed: Empty/unreadable | File: {filename}")
                return {
                    'filename': secure_filename(filename),
                    'text': None,
                    'success': False,
                    'error': error_msg
                }
            
            logger.info(f"Resume parsing successful: {filename} | Text length: {len(text)} characters")
            return {
                'filename': secure_filename(filename),
                'text': text,
                'success': True,
                'error': None
            }
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"Exception during resume parsing: {filename} | Error: {error_msg}")
            error_logger.exception(f"Resume parsing exception | File: {filename} | Error: {error_msg}")
            return {
                'filename': secure_filename(filename),
                'text': None,
                'success': False,
                'error': error_msg
            }