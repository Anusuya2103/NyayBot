from typing import Dict, Any, List, Optional
import logging
from uuid import UUID

from app.repositories.authority_repository import AuthorityRepository
from app.schemas.authority import AuthorityResponse

logger = logging.getLogger(__name__)

class AuthorityAgent:
    """Agent responsible for finding government authorities"""
    
    def __init__(self, authority_repository: AuthorityRepository):
        self.authority_repository = authority_repository
    
    async def find(
        self,
        state: Optional[str] = None,
        district: Optional[str] = None,
        authority_type: Optional[str] = None,
        query: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        radius_km: float = 10,
        limit: int = 20
    ) -> Dict[str, Any]:
        """Find authorities based on criteria"""
        
        authorities = []
        
        # If coordinates provided, search nearby
        if latitude is not None and longitude is not None:
            authorities = await self.authority_repository.get_nearby(
                latitude=latitude,
                longitude=longitude,
                radius_km=radius_km,
                limit=limit
            )
        else:
            # Text search
            authorities, total = await self.authority_repository.search(
                query=query,
                state=state,
                district=district,
                authority_type=authority_type,
                limit=limit
            )
        
        # Format results
        formatted = []
        for authority in authorities:
            formatted.append({
                "name": authority.name,
                "type": authority.type,
                "department": authority.department,
                "address": authority.address,
                "phone": authority.phone,
                "email": authority.email,
                "website": authority.website,
                "state": authority.state,
                "district": authority.district,
                "operating_hours": authority.operating_hours
            })
        
        # Generate human-readable response
        response_text = self._format_response(formatted, state, district)
        
        return {
            "authorities": formatted,
            "formatted_response": response_text,
            "count": len(formatted)
        }
    
    def _format_response(
        self,
        authorities: List[Dict[str, Any]],
        state: Optional[str],
        district: Optional[str]
    ) -> str:
        """Format authorities into a human-readable response"""
        
        if not authorities:
            location = f" in {district}, {state}" if state and district else ""
            return f"I couldn't find any authorities{location}. Please try with different search terms or check your spelling."
        
        response = f"Here are the authorities I found:\n\n"
        
        for i, authority in enumerate(authorities, 1):
            response += f"{i}. **{authority['name']}**\n"
            if authority.get("department"):
                response += f"   Department: {authority['department']}\n"
            if authority.get("address"):
                response += f"   Address: {authority['address']}\n"
            if authority.get("phone"):
                response += f"   Phone: {authority['phone']}\n"
            if authority.get("email"):
                response += f"   Email: {authority['email']}\n"
            if authority.get("website"):
                response += f"   Website: {authority['website']}\n"
            if authority.get("operating_hours"):
                response += f"   Hours: {authority['operating_hours']}\n"
            response += "\n"
        
        response += "\nPlease verify the details before visiting or contacting them."
        
        return response