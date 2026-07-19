from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk, DocumentStatus, DocumentType
from app.repositories.base import BaseRepository

class DocumentRepository(BaseRepository[Document]):
    """Repository for document operations"""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Document, session)
    
    async def get_user_documents(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        status: Optional[DocumentStatus] = None,
        file_type: Optional[DocumentType] = None
    ) -> Tuple[List[Document], int]:
        """Get user's documents with pagination and filtering"""
        query = select(Document).where(Document.user_id == user_id)
        
        if status:
            query = query.where(Document.status == status)
        if file_type:
            query = query.where(Document.file_type == file_type)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar()
        
        # Get paginated results
        query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(query)
        documents = result.scalars().all()
        
        return list(documents), total or 0
    
    async def get_document_with_chunks(self, document_id: UUID, user_id: UUID) -> Optional[Document]:
        """Get document with its chunks"""
        query = select(Document).where(
            and_(Document.id == document_id, Document.user_id == user_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
    
    async def create_document(self, user_id: UUID, **kwargs) -> Document:
        """Create a new document"""
        document = Document(user_id=user_id, **kwargs)
        self.session.add(document)
        await self.session.flush()
        await self.session.refresh(document)
        return document
    
    async def update_document_status(
        self,
        document_id: UUID,
        status: DocumentStatus,
        error: Optional[str] = None
    ) -> Optional[Document]:
        """Update document processing status"""
        document = await self.get_by_id(document_id)
        if not document:
            return None
        
        document.status = status
        if error:
            document.processing_error = error
        
        await self.session.flush()
        await self.session.refresh(document)
        return document
    
    async def add_chunk(self, document_id: UUID, chunk_index: int, content: str, **kwargs) -> DocumentChunk:
        """Add a chunk to a document"""
        chunk = DocumentChunk(
            document_id=document_id,
            chunk_index=chunk_index,
            content=content,
            **kwargs
        )
        self.session.add(chunk)
        await self.session.flush()
        await self.session.refresh(chunk)
        return chunk
    
    async def get_document_chunks(self, document_id: UUID) -> List[DocumentChunk]:
        """Get all chunks for a document"""
        query = select(DocumentChunk).where(
            DocumentChunk.document_id == document_id
        ).order_by(DocumentChunk.chunk_index)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def search_chunks(
        self,
        user_id: UUID,
        search_query: str,
        limit: int = 10
    ) -> List[Tuple[DocumentChunk, Document]]:
        """Search document chunks by content"""
        query = select(DocumentChunk, Document).join(
            Document, DocumentChunk.document_id == Document.id
        ).where(
            and_(
                Document.user_id == user_id,
                DocumentChunk.content.ilike(f"%{search_query}%")
            )
        ).limit(limit)
        
        result = await self.session.execute(query)
        return [(chunk, doc) for chunk, doc in result.all()]
    
    async def increment_embedding_count(self, document_id: UUID, count: int):
        """Increment embedding count for a document"""
        document = await self.get_by_id(document_id)
        if document:
            document.embedding_count = (document.embedding_count or 0) + count
            document.is_indexed = True
            await self.session.flush()
    
    async def get_chunks_by_document_id(self, document_id: UUID) -> List[DocumentChunk]:
        """Get all chunks for a document"""
        query = select(DocumentChunk).where(
            DocumentChunk.document_id == document_id
        ).order_by(DocumentChunk.chunk_index)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def update_chunk_search_vector(self, chunk_id: UUID) -> None:
        """Update search vector for a chunk"""
        await self.session.execute(
            text("""
                UPDATE document_chunks
                SET search_vector = to_tsvector('english', content)
                WHERE id = :chunk_id
            """),
            {"chunk_id": str(chunk_id)}
        )
        await self.session.commit()
