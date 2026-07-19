import os
import uuid
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.models.document import Document, DocumentChunk, DocumentStatus, DocumentType
from app.services.embeddings_service import EmbeddingService
from app.services.vector_store import FAISSVectorStore

logger = logging.getLogger(__name__)


class DocumentService:
    """
    Service for document processing and management.
    
    Features:
      - Text extraction (PDF, DOCX, TXT, Image OCR)
      - Intelligent chunking with overlap
      - Embedding generation
      - FAISS indexing
      - Incremental updates
      - Document deletion with vector cleanup
    """
    
    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[FAISSVectorStore] = None,
    ):
        self.upload_dir = "uploads"
        os.makedirs(self.upload_dir, exist_ok=True)
        
        # Services will be injected via setter or during initialization
        self._embedding_service = embedding_service
        self._vector_store = vector_store
    
    def set_services(
        self,
        embedding_service: EmbeddingService,
        vector_store: FAISSVectorStore,
    ) -> None:
        """Set embedding and vector store services."""
        self._embedding_service = embedding_service
        self._vector_store = vector_store
    
    async def process_document(self, document: Document) -> dict:
        """
        Process uploaded document (extract text, generate chunks, create embeddings).
        
        Steps:
          1. Extract text from document
          2. Chunk text with overlap
          3. Generate embeddings for chunks
          4. Index embeddings in FAISS
          5. Update document status
        """
        try:
            # Update status to processing
            document.status = DocumentStatus.PROCESSING
            await self._save_document(document)
            
            # Extract text based on file type
            content = await self._extract_text(document)
            document.content = content
            
            # Generate summary if content is long enough
            if content and len(content) > 500:
                document.summary = await self._generate_summary(content)
            
            # Chunk the document
            chunks = await self._chunk_document(document, content)
            
            # Generate embeddings and index (if services available)
            if self._embedding_service and self._vector_store and chunks:
                await self._index_chunks(document.id, chunks)
                document.embedding_count = len(chunks)
                document.is_indexed = True
            
            # Update status to completed
            document.status = DocumentStatus.COMPLETED
            await self._save_document(document)
            
            return {
                "status": "completed",
                "chunks_count": len(chunks),
                "content_length": len(content) if content else 0,
                "summary": document.summary,
                "indexed": document.is_indexed,
            }
            
        except Exception as e:
            logger.error(f"Failed to process document {document.id}: {str(e)}")
            document.status = DocumentStatus.FAILED
            document.processing_error = str(e)
            await self._save_document(document)
            raise
    
    async def _extract_text(self, document: Document) -> Optional[str]:
        """Extract text from document based on file type"""
        file_path = document.file_path
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        try:
            if document.file_type == DocumentType.TXT:
                return await self._extract_from_txt(file_path)
            elif document.file_type == DocumentType.PDF:
                return await self._extract_from_pdf(file_path)
            elif document.file_type == DocumentType.DOCX:
                return await self._extract_from_docx(file_path)
            elif document.file_type == DocumentType.IMAGE:
                return await self._extract_from_image(file_path)
            else:
                logger.warning(f"Unsupported file type: {document.file_type}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to extract text from {file_path}: {str(e)}")
            raise
    
    async def _extract_from_txt(self, file_path: str) -> str:
        """Extract text from TXT file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    async def _extract_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file"""
        try:
            import PyPDF2
            
            with open(file_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)
                text = ""
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                return text.strip()
        except ImportError:
            logger.warning("PyPDF2 not installed, returning empty text")
            return ""
    
    async def _extract_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX file"""
        try:
            from docx import Document as DocxDocument
            
            doc = DocxDocument(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text.strip()
        except ImportError:
            logger.warning("python-docx not installed, returning empty text")
            return ""
    
    async def _extract_from_image(self, file_path: str) -> str:
        """Extract text from image using OCR"""
        try:
            import pytesseract
            from PIL import Image
            
            image = Image.open(file_path)
            text = pytesseract.image_to_string(image)
            return text.strip()
        except ImportError:
            logger.warning("pytesseract or PIL not installed, returning empty text")
            return ""
    
    async def _chunk_document(self, document: Document, content: str) -> List[dict]:
        """
        Chunk document into smaller pieces for RAG.
        
        Strategy:
          - Split by paragraphs first (preserves semantic boundaries)
          - Fall back to fixed-size chunks with overlap
          - Minimum chunk size to avoid tiny fragments
        """
        if not content:
            return []
        
        from app.config.config import get_settings
        settings = get_settings()
        
        chunk_size = settings.CHUNK_SIZE
        chunk_overlap = settings.CHUNK_OVERLAP
        min_chunk_size = settings.CHUNK_MIN_SIZE
        
        chunks = []
        start = 0
        chunk_index = 0
        
        while start < len(content):
            end = start + chunk_size
            chunk_text = content[start:end]
            
            # Try to break at paragraph boundary
            if end < len(content):
                last_newline = chunk_text.rfind('\n\n')
                if last_newline > chunk_size * 0.5:
                    end = start + last_newline
                    chunk_text = content[start:end]
            
            # Skip chunks that are too small
            if len(chunk_text.strip()) < min_chunk_size:
                start = end - chunk_overlap
                continue
            
            chunks.append({
                "chunk_index": chunk_index,
                "content": chunk_text.strip(),
                "page_number": None,
                "section": None,
            })
            
            chunk_index += 1
            start = end - chunk_overlap
        
        # Save chunks to database
        from app.database.database import get_session
        from app.repositories.document_repository import DocumentRepository
        
        async with get_session() as session:
            doc_repo = DocumentRepository(session)
            for chunk_data in chunks:
                await doc_repo.add_chunk(
                    document_id=document.id,
                    **chunk_data
                )
        
        return chunks
    
    async def _generate_summary(self, content: str, max_length: int = 500) -> str:
        """Generate summary of document content"""
        # TODO: Implement LLM-based summarization
        # For now, return first N characters
        if len(content) <= max_length:
            return content
        return content[:max_length] + "..."
    
    async def _index_chunks(
        self,
        document_id: uuid.UUID,
        chunks: List[dict],
    ) -> None:
        """
        Generate embeddings for chunks and index in FAISS.
        
        Args:
            document_id: Document UUID
            chunks: List of chunk dictionaries
        """
        if not chunks:
            return
        
        try:
            # Extract texts
            texts = [chunk["content"] for chunk in chunks]
            
            # Generate embeddings (batch)
            embeddings = await self._embedding_service.embed_batch(texts)
            
            # Prepare chunk IDs and metadata
            chunk_ids = [str(uuid.uuid4()) for _ in chunks]
            metadata = []
            
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                if embedding is None:
                    logger.warning(f"Failed to embed chunk {i} for document {document_id}")
                    continue
                
                # Save chunk with embedding
                from app.database.database import get_session
                from app.repositories.document_repository import DocumentRepository
                
                async with get_session() as session:
                    doc_repo = DocumentRepository(session)
                    await doc_repo.add_chunk(
                        document_id=document_id,
                        chunk_id=chunk_ids[i],
                        embedding=embedding.tolist(),
                        **chunk
                    )
                
                # Prepare metadata for vector store
                metadata.append({
                    "document_id": str(document_id),
                    "chunk_id": chunk_ids[i],
                    "content": chunk["content"],
                    "chunk_index": chunk["chunk_index"],
                    "page_number": chunk.get("page_number"),
                    "section": chunk.get("section"),
                })
            
            # Add to vector store
            if metadata:
                await self._vector_store.add_vectors(
                    chunk_ids=chunk_ids,
                    embeddings=np.array([e for e in embeddings if e is not None]),
                    metadata=metadata,
                )
            
            logger.info(f"Indexed {len(metadata)} chunks for document {document_id}")
            
        except Exception as e:
            logger.error(f"Failed to index chunks for document {document_id}: {e}")
            raise
    
    async def _save_document(self, document: Document):
        """Save document to database."""
        from app.database.database import get_session
        
        async with get_session() as session:
            session.add(document)
            await session.commit()
            await session.refresh(document)
    
    async def delete_document(self, document: Document) -> None:
        """
        Delete document and its file.
        
        Steps:
          1. Delete file from filesystem
          2. Remove vectors from FAISS index
          3. Delete from database (cascades to chunks)
        """
        # Delete file from filesystem
        if os.path.exists(document.file_path):
            try:
                os.remove(document.file_path)
            except Exception as e:
                logger.error(f"Failed to delete file {document.file_path}: {str(e)}")
        
        # Remove vectors from vector store
        if self._vector_store and document.is_indexed:
            try:
                # Get all chunk IDs for this document
                from app.database.database import get_session
                from app.repositories.document_repository import DocumentRepository
                
                async with get_session() as session:
                    doc_repo = DocumentRepository(session)
                    chunks = await doc_repo.get_chunks_by_document_id(document.id)
                    chunk_ids = [str(chunk.id) for chunk in chunks]
                
                if chunk_ids:
                    await self._vector_store.remove_vectors(chunk_ids)
                    logger.info(f"Removed {len(chunk_ids)} vectors for document {document.id}")
            except Exception as e:
                logger.error(f"Failed to remove vectors for document {document.id}: {e}")
        
        # Delete from database (cascades to chunks)
        from app.database.database import get_session
        
        async with get_session() as session:
            await session.delete(document)
            await session.commit()
