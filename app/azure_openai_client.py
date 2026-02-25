import os
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json
import time
from typing import Optional
from app.logger_config import get_logger, get_api_logger, get_error_logger

logger = get_logger(__name__)
api_logger = get_api_logger()
error_logger = get_error_logger()

class AzureOpenAIClient:
    """Client for Azure OpenAI API with connection pooling for better performance"""
    
    def __init__(self, api_key: str, endpoint: str):
        self.api_key = api_key
        self.endpoint = endpoint
        self.headers = {
            'Content-Type': 'application/json',
            'api-key': self.api_key
        }
        
        # Create session with connection pooling and retry strategy
        self.session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.3,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"]
        )
        
        # Mount adapter with connection pooling
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,  # Number of connection pools
            pool_maxsize=20,  # Max connections per pool
            pool_block=False
        )
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        logger.info("Azure OpenAI client initialized with connection pooling")
        api_logger.info(f"Azure OpenAI client initialized | Endpoint: {self.endpoint}")
    
    def summarize_resume(self, resume_text: str) -> Optional[str]:
        """
        Summarize resume text using Azure OpenAI
        
        Args:
            resume_text: Extracted text from resume
            
        Returns:
            Summarized text or None if error
        """
        start_time = time.time()
        
        logger.info(f"Starting resume summarization | Text length: {len(resume_text)} characters")
        api_logger.info(f"API call initiated | Text length: {len(resume_text)} characters")
        
        if not resume_text or len(resume_text.strip()) < 50:
            logger.warning("Resume text too short for summarization")
            api_logger.warning("Summarization skipped: Text too short")
            return "Resume text too short or empty."
        
        # Truncate if too long (Azure OpenAI has token limits)
        original_length = len(resume_text)
        max_chars = 12000  # Leave room for prompt
        if len(resume_text) > max_chars:
            resume_text = resume_text[:max_chars] + "..."
            logger.info(f"Text truncated from {original_length} to {max_chars} characters")
            api_logger.info(f"Text truncated: {original_length} -> {max_chars} characters")
        
        prompt = f"""Analyze the following resume and extract structured information. Return ONLY valid JSON in this exact format:

{{
    "summary": "A concise 100-word professional summary",
    "profile": "Job title/Role (e.g., Senior Data Scientist, Software Engineer)",
    "years_experience": "X years",
    "key_experience": [
        "Key achievement or role 1",
        "Key achievement or role 2",
        "Key achievement or role 3"
    ],
    "skills": [
        "Skill 1",
        "Skill 2",
        "Skill 3"
    ],
    "education": "Degree and institution",
    "technologies": [
        "Technology 1",
        "Technology 2",
        "Technology 3"
    ]
}}

Resume Content:
{resume_text}

Extract the most important information. Keep arrays to maximum 5-7 items. Return ONLY the JSON, no additional text."""

        # Build payload with JSON mode support
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert resume analyst. Always respond with valid JSON only. Create concise, professional summaries that highlight candidates' experience, education, and technical skills."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,
            "max_tokens": 500,
            "top_p": 0.95,
            "frequency_penalty": 0,
            "presence_penalty": 0
        }
        
        # Try to add JSON mode if supported (some API versions may not support this)
        try:
            payload["response_format"] = {"type": "json_object"}
        except:
            pass
        
        try:
            logger.debug(f"Sending request to Azure OpenAI API")
            api_logger.info(f"API request sent | Payload size: {len(json.dumps(payload))} bytes")
            
            # Use session for connection pooling (reuses connections)
            response = self.session.post(
                self.endpoint,
                headers=self.headers,
                json=payload,
                timeout=25  # Slightly reduced timeout for faster failure detection
            )
            
            elapsed_time = time.time() - start_time
            
            logger.info(f"API response received | Status: {response.status_code} | Time: {elapsed_time:.2f}s")
            api_logger.info(f"API response | Status: {response.status_code} | Response time: {elapsed_time:.2f}s")
            
            if response.status_code == 200:
                result = response.json()
                
                # Log API response details
                if 'usage' in result:
                    usage = result['usage']
                    api_logger.info(f"API usage | Tokens: {usage.get('total_tokens', 'N/A')} | "
                                  f"Prompt: {usage.get('prompt_tokens', 'N/A')} | "
                                  f"Completion: {usage.get('completion_tokens', 'N/A')}")
                
                if 'choices' in result and len(result['choices']) > 0:
                    content = result['choices'][0]['message']['content'].strip()
                    try:
                        # Try to extract JSON from response (might be wrapped in markdown code blocks)
                        json_content = content
                        if '```json' in content:
                            # Extract JSON from markdown code block
                            start = content.find('```json') + 7
                            end = content.find('```', start)
                            if end != -1:
                                json_content = content[start:end].strip()
                        elif '```' in content:
                            # Extract JSON from generic code block
                            start = content.find('```') + 3
                            end = content.find('```', start)
                            if end != -1:
                                json_content = content[start:end].strip()
                        
                        # Parse JSON response
                        structured_data = json.loads(json_content)
                        
                        # Validate required fields
                        if not isinstance(structured_data, dict):
                            raise ValueError("Response is not a JSON object")
                        
                        # Ensure summary exists
                        if 'summary' not in structured_data:
                            structured_data['summary'] = content[:200] + "..." if len(content) > 200 else content
                        
                        logger.info(f"Structured data extracted successfully | Keys: {list(structured_data.keys())}")
                        api_logger.info(f"Structured extraction successful | Time: {elapsed_time:.2f}s")
                        return structured_data
                    except (json.JSONDecodeError, ValueError) as e:
                        logger.warning(f"Failed to parse JSON, using fallback: {str(e)}")
                        api_logger.warning(f"JSON parsing failed, using fallback summary")
                        # Fallback: return as summary string
                        return {"summary": content}
                else:
                    error_msg = "Error: Unexpected response format from API."
                    logger.error(f"Unexpected API response format: {result}")
                    api_logger.error(f"API error: Unexpected response format")
                    error_logger.error(f"Azure OpenAI API error: Unexpected response format | Response: {json.dumps(result)}")
                    return error_msg
            else:
                error_msg = f"Error: API returned status {response.status_code}. {response.text}"
                logger.error(f"API error: Status {response.status_code} | Response: {response.text}")
                api_logger.error(f"API error | Status: {response.status_code} | Response: {response.text[:200]}")
                error_logger.error(f"Azure OpenAI API error | Status: {response.status_code} | Response: {response.text}")
                return error_msg
                
        except requests.exceptions.Timeout:
            elapsed_time = time.time() - start_time
            error_msg = f"Error connecting to Azure OpenAI: Request timeout after {elapsed_time:.2f}s"
            logger.error(f"API timeout after {elapsed_time:.2f}s")
            api_logger.error(f"API timeout | Time: {elapsed_time:.2f}s")
            error_logger.error(f"Azure OpenAI API timeout | Time: {elapsed_time:.2f}s")
            return error_msg
        except requests.exceptions.RequestException as e:
            elapsed_time = time.time() - start_time
            error_msg = f"Error connecting to Azure OpenAI: {str(e)}"
            logger.exception(f"API request exception: {str(e)}")
            api_logger.error(f"API request exception | Error: {str(e)} | Time: {elapsed_time:.2f}s")
            error_logger.exception(f"Azure OpenAI API request exception | Error: {str(e)}")
            return error_msg
        except Exception as e:
            elapsed_time = time.time() - start_time
            error_msg = f"Error processing request: {str(e)}"
            logger.exception(f"Unexpected error in summarize_resume: {str(e)}")
            api_logger.error(f"Unexpected error | Error: {str(e)} | Time: {elapsed_time:.2f}s")
            error_logger.exception(f"Unexpected error in Azure OpenAI client | Error: {str(e)}")
            return error_msg
    
    def rewrite_query(self, user_query: str) -> Optional[str]:
        """
        Rewrite and improve user search query using Azure OpenAI
        Handles typos, unclear queries, and improves them for better semantic search
        
        Args:
            user_query: Original user query (may have typos or be unclear)
            
        Returns:
            Rewritten/improved query or original query if rewriting fails
        """
        start_time = time.time()
        
        logger.info(f"Rewriting query: '{user_query}'")
        api_logger.info(f"Query rewriting initiated | Original: '{user_query}'")
        
        if not user_query or len(user_query.strip()) < 3:
            logger.warning("Query too short for rewriting")
            return user_query.strip()
        
        prompt = f"""You are a query rewriting assistant for a resume search system. Your task is to improve user queries for better semantic search results.

Rules:
1. Fix spelling mistakes and typos
2. Expand abbreviations (e.g., "exp" -> "experience", "yr" -> "years")
3. Clarify vague queries (e.g., "python dev" -> "python developer")
4. Normalize experience formats (e.g., "6.5 ear exp" -> "6.5 years experience", "6.5 yr" -> "6.5 years")
5. Extract key search terms: years of experience, skills, technologies, job titles
6. Keep the intent and meaning the same
7. Return ONLY the improved query, no explanations or additional text
8. If the query is already clear, return it as-is

Examples:
- "show me candita with 6.5 ear exp" -> "candidate with 6.5 years experience"
- "python dev 5 yr" -> "python developer with 5 years experience"
- "data scient with ml" -> "data scientist with machine learning experience"
- "find someone with azure" -> "candidate with Azure experience"

User Query: {user_query}

Improved Query:"""

        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert at rewriting and improving search queries. Always return only the improved query text, nothing else."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.2,  # Low temperature for consistent rewriting
            "max_tokens": 100,
            "top_p": 0.95
        }
        
        try:
            logger.debug(f"Sending query rewrite request to Azure OpenAI API")
            api_logger.info(f"Query rewrite request sent")
            
            response = self.session.post(
                self.endpoint,
                headers=self.headers,
                json=payload,
                timeout=15  # Shorter timeout for quick rewriting
            )
            
            elapsed_time = time.time() - start_time
            
            logger.info(f"Query rewrite response received | Status: {response.status_code} | Time: {elapsed_time:.2f}s")
            api_logger.info(f"Query rewrite response | Status: {response.status_code} | Time: {elapsed_time:.2f}s")
            
            if response.status_code == 200:
                result = response.json()
                
                if 'choices' in result and len(result['choices']) > 0:
                    rewritten_query = result['choices'][0]['message']['content'].strip()
                    
                    # Clean up the response (remove quotes if wrapped)
                    rewritten_query = rewritten_query.strip('"').strip("'").strip()
                    
                    # If rewriting failed or returned empty, use original
                    if not rewritten_query or len(rewritten_query) < 3:
                        logger.warning(f"Query rewrite returned empty, using original")
                        return user_query.strip()
                    
                    logger.info(f"Query rewritten successfully | Original: '{user_query}' | Rewritten: '{rewritten_query}'")
                    api_logger.info(f"Query rewrite successful | Original: '{user_query}' | Rewritten: '{rewritten_query}' | Time: {elapsed_time:.2f}s")
                    return rewritten_query
                else:
                    logger.warning(f"Unexpected response format in query rewrite, using original query")
                    return user_query.strip()
            else:
                logger.warning(f"Query rewrite API error: Status {response.status_code}, using original query")
                api_logger.warning(f"Query rewrite API error | Status: {response.status_code}")
                return user_query.strip()
                
        except requests.exceptions.Timeout:
            elapsed_time = time.time() - start_time
            logger.warning(f"Query rewrite timeout after {elapsed_time:.2f}s, using original query")
            api_logger.warning(f"Query rewrite timeout | Time: {elapsed_time:.2f}s")
            return user_query.strip()
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.warning(f"Query rewrite error: {str(e)}, using original query")
            api_logger.warning(f"Query rewrite error | Error: {str(e)} | Time: {elapsed_time:.2f}s")
            return user_query.strip()