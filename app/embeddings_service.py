import os
import uuid
import numpy as np
import threading
from typing import List, Dict, Tuple, Optional
from sklearn.metrics.pairwise import cosine_similarity

# Disable progress bars from sentence-transformers/tqdm
os.environ['TQDM_DISABLE'] = '1'

# Lazy import to avoid blocking app startup if package not installed
try:
    from sentence_transformers import SentenceTransformer
    # Suppress tqdm progress bars
    import warnings
    warnings.filterwarnings('ignore', category=UserWarning)
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    SentenceTransformer = None

from app.logger_config import get_logger, get_api_logger, get_error_logger
from app.database import ResumeDatabase

logger = get_logger(__name__)
api_logger = get_api_logger()
error_logger = get_error_logger()

class EmbeddingsService:
    """Service for generating embeddings and performing semantic search using local MiniLM model"""
    
    def __init__(self, api_key: str = None, endpoint: str = None, session_id: str = None):
        # OPTIMIZED: Lazy model loading - model loads only when first needed
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            error_msg = "sentence-transformers package not installed. Run: pip install sentence-transformers"
            logger.error(error_msg)
            raise ImportError(error_msg)
        
        # Model will be loaded lazily on first use
        self.model = None
        self._model_loading = False
        self._model_lock = threading.Lock()
        
        # Initialize database
        self.db = ResumeDatabase()
        
        # Initialize embeddings store
        self.embeddings_store = []
        
        # Session ID for tracking resumes
        self.session_id = session_id or str(uuid.uuid4())
        logger.info(f"EmbeddingsService initialized (model will load on first use) | session_id: {self.session_id}")
        
        # Load existing resumes from database
        self._load_resumes_from_db()
    
    def _ensure_model_loaded(self):
        """Lazy load model only when needed (thread-safe)"""
        if self.model is not None:
            return
        
        # Thread-safe loading
        if self._model_lock:
            with self._model_lock:
                # Double-check after acquiring lock
                if self.model is not None:
                    return
                if self._model_loading:
                    # Another thread is loading, wait
                    while self._model_loading:
                        import time
                        time.sleep(0.1)
                    return
                
                self._model_loading = True
        
        try:
            logger.info("Loading MiniLM embedding model (lazy load, first use)...")
            print("Loading MiniLM model from local cache...")
            # Using all-MiniLM-L6-v2 - fast, lightweight, good quality
            # Model is automatically cached in ~/.cache/huggingface/ after first download
            # First run: Downloads ~80MB (one time only)
            # Subsequent runs: Loads from cache (fast, ~10-20 seconds)
            # Disable progress bars during model loading
            self.model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
            logger.info("MiniLM embedding model loaded successfully and ready!")
            print("✓ MiniLM model loaded successfully!")
        except Exception as e:
            logger.error(f"Failed to load MiniLM model: {str(e)}")
            error_logger.exception(f"Failed to load MiniLM model: {str(e)}")
            raise
        finally:
            if self._model_lock:
                self._model_loading = False
    
    def _load_resumes_from_db(self):
        """Load resumes from database into memory"""
        try:
            resumes = self.db.get_all_resumes()
            self.embeddings_store = resumes
            logger.info(f"Loaded {len(resumes)} resumes from database into memory")
        except Exception as e:
            logger.warning(f"Failed to load resumes from database: {str(e)}")
            self.embeddings_store = []
    
    def generate_embedding(self, text: str, show_progress_bar: bool = False) -> Optional[List[float]]:
        """
        Generate embedding for a given text using local MiniLM model
        
        Args:
            text: Text to embed
            show_progress_bar: Whether to show progress bar (default: False for performance)
            
        Returns:
            Embedding vector or None if error
        """
        # Lazy load model on first use
        self._ensure_model_loaded()
        
        if not text or len(text.strip()) < 10:
            logger.warning("Text too short for embedding")
            return None
            
        # Truncate if too long (MiniLM handles up to ~512 tokens, ~4000 chars)
        max_chars = 4000
        if len(text) > max_chars:
            text = text[:max_chars] + "..."
            logger.debug(f"Text truncated to {max_chars} characters for embedding")
        
        try:
            logger.debug(f"Generating embedding with MiniLM | Text length: {len(text)} characters")
            # MiniLM model.encode() returns numpy array, convert to list
            # Disable progress bar for better performance
            embedding = self.model.encode(
                text, 
                convert_to_numpy=True,
                show_progress_bar=show_progress_bar,
                normalize_embeddings=True  # Normalize for better cosine similarity
            ).tolist()
            logger.debug(f"Embedding generated successfully | Dimensions: {len(embedding)}")
            return embedding
                
        except Exception as e:
            logger.exception(f"Error generating embedding: {str(e)}")
            error_logger.exception(f"Error generating embedding: {str(e)}")
            return None
    
    def generate_embeddings_batch(self, texts: List[str], show_progress_bar: bool = False) -> List[Optional[List[float]]]:
        """
        Generate embeddings for multiple texts in batch (much faster than individual calls)
        
        Args:
            texts: List of texts to embed
            show_progress_bar: Whether to show progress bar
            
        Returns:
            List of embedding vectors (None for failed embeddings)
        """
        # Lazy load model on first use
        self._ensure_model_loaded()
        
        if not texts:
            return []
        
        # Filter and truncate texts
        processed_texts = []
        valid_indices = []
        max_chars = 4000
        
        for i, text in enumerate(texts):
            if text and len(text.strip()) >= 10:
                if len(text) > max_chars:
                    text = text[:max_chars] + "..."
                processed_texts.append(text)
                valid_indices.append(i)
        
        if not processed_texts:
            return [None] * len(texts)
        
        try:
            logger.debug(f"Generating batch embeddings for {len(processed_texts)} texts")
            # Batch encoding is much faster - processes all texts in one call
            embeddings = self.model.encode(
                processed_texts,
                convert_to_numpy=True,
                show_progress_bar=show_progress_bar,
                batch_size=32,
                normalize_embeddings=True
            ).tolist()
            
            # Map results back to original indices
            result = [None] * len(texts)
            for idx, embedding in zip(valid_indices, embeddings):
                result[idx] = embedding
            
            logger.debug(f"Batch embeddings generated successfully | Count: {len(processed_texts)}")
            return result
            
        except Exception as e:
            logger.exception(f"Error generating batch embeddings: {str(e)}")
            error_logger.exception(f"Error generating batch embeddings: {str(e)}")
            return [None] * len(texts)
    
    def add_resume_embedding(self, filename: str, summary: str, structured_data: Optional[Dict] = None, session_id: str = None):
        """
        Add a resume's embedding to the store and database
        
        Args:
            filename: Resume filename
            summary: Resume summary text
            structured_data: Optional structured data dictionary
            session_id: Optional session ID (uses instance session_id if not provided)
        """
        # Use provided session_id or instance session_id
        resume_session_id = session_id or self.session_id
        
        # Create searchable text from summary and structured data
        searchable_text = summary
        if structured_data:
            # Add key information to searchable text
            parts = []
            if structured_data.get('profile'):
                parts.append(f"Profile: {structured_data['profile']}")
            if structured_data.get('years_experience'):
                parts.append(f"Experience: {structured_data['years_experience']}")
            if structured_data.get('skills'):
                parts.append(f"Skills: {', '.join(structured_data['skills'])}")
            if structured_data.get('technologies'):
                parts.append(f"Technologies: {', '.join(structured_data['technologies'])}")
            if structured_data.get('education'):
                parts.append(f"Education: {structured_data['education']}")
            searchable_text = f"{summary}\n{' '.join(parts)}"
        
        embedding = self.generate_embedding(searchable_text)
        if embedding:
            resume_data = {
                'filename': filename,
                'summary': summary,
                'structured_data': structured_data,
                'embedding': embedding,
                'searchable_text': searchable_text,
                'session_id': resume_session_id
            }
            
            # Add to in-memory store
            self.embeddings_store.append(resume_data)
            
            # Save to database
            self.db.add_resume(
                session_id=resume_session_id,
                filename=filename,
                summary=summary,
                structured_data=structured_data,
                embedding=embedding,
                searchable_text=searchable_text
            )
            
            logger.info(f"Added embedding for resume: {filename} | Session: {resume_session_id} | Total resumes: {len(self.embeddings_store)}")
            return True
        else:
            logger.error(f"Failed to generate embedding for: {filename}")
            return False
    
    def search(self, query: str, top_k: int = 5, session_id: Optional[str] = None) -> List[Tuple[Dict, float]]:
        """
        Search resumes using semantic similarity with MiniLM embeddings
        
        Args:
            query: Search query text
            top_k: Number of top results to return
            session_id: Optional session ID to filter results (None = search all)
            
        Returns:
            List of tuples (resume_data, similarity_score) sorted by similarity
        """
        # Load resumes from database if needed
        if not self.embeddings_store or len(self.embeddings_store) == 0:
            logger.info("No resumes in memory, loading from database...")
            self._load_resumes_from_db()
        
        # Filter by session if specified
        resumes_to_search = self.embeddings_store
        if session_id:
            resumes_to_search = [r for r in self.embeddings_store if r.get('session_id') == session_id]
        
        if not resumes_to_search or len(resumes_to_search) == 0:
            logger.warning(f"No resumes found for search (session_id: {session_id})")
            return []
        
        # Generate query embedding
        query_embedding = self.generate_embedding(query)
        if not query_embedding:
            logger.error("Failed to generate query embedding")
            return []
        
        # Optimize: Batch compute all similarities at once (much faster)
        query_vector = np.array(query_embedding).reshape(1, -1)
        
        # Collect all valid resume embeddings
        valid_resumes = []
        resume_embeddings = []
        
        for resume_data in resumes_to_search:
            embedding = resume_data.get('embedding')
            if embedding is not None:
                try:
                    resume_embeddings.append(embedding)
                    valid_resumes.append(resume_data)
                except Exception as e:
                    logger.warning(f"Invalid embedding for {resume_data.get('filename', 'unknown')}: {str(e)}")
                    continue
        
        if not resume_embeddings:
            logger.warning("No valid embeddings found for similarity calculation")
            return []
        
        # Batch compute all similarities at once (vectorized operation - much faster)
        try:
            resume_vectors = np.array(resume_embeddings)
            # Compute cosine similarity for all resumes at once
            similarities_matrix = cosine_similarity(query_vector, resume_vectors)[0]
            
            # Create list of (resume_data, similarity) tuples
            similarities = [
                (valid_resumes[i], float(similarities_matrix[i]))
                for i in range(len(valid_resumes))
            ]
        except Exception as e:
            logger.exception(f"Error in batch similarity calculation: {str(e)}")
            # Fallback to individual calculation
            similarities = []
            for resume_data, embedding in zip(valid_resumes, resume_embeddings):
                try:
                    resume_vector = np.array(embedding).reshape(1, -1)
                    similarity = cosine_similarity(query_vector, resume_vector)[0][0]
                    similarities.append((resume_data, float(similarity)))
                except Exception as e:
                    logger.warning(f"Error calculating similarity for {resume_data.get('filename', 'unknown')}: {str(e)}")
                    continue
        
        if not similarities:
            logger.warning("No similarities calculated")
            return []
        
        # Sort by similarity (descending) and return top_k
        similarities.sort(key=lambda x: x[1], reverse=True)
        results = similarities[:top_k]
        
        logger.info(f"Semantic search completed | Query: '{query}' | Results: {len(results)} | Searched: {len(resumes_to_search)} resumes")
        return results
    
    def clear_store(self, session_id: Optional[str] = None):
        """Clear stored embeddings (from memory and optionally from database)"""
        if session_id:
            # Clear specific session
            self.db.delete_session(session_id)
            self.embeddings_store = [r for r in self.embeddings_store if r.get('session_id') != session_id]
            logger.info(f"Cleared embeddings for session: {session_id}")
        else:
            # Clear all
            self.embeddings_store.clear()
            logger.info("Embeddings store cleared from memory (database preserved)")
    
    def get_session_id(self) -> str:
        """Get current session ID"""
        return self.session_id
    
    def set_session_id(self, session_id: str):
        """Set session ID"""
        self.session_id = session_id
        logger.info(f"Session ID changed to: {session_id}")
