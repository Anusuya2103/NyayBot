from typing import Dict, Any, List, Optional
import re
import json
import logging

from app.services.llm_service import LLMService
from app.utils.constants import INTENT_PATTERNS

logger = logging.getLogger(__name__)

class IntentAgent:
    """Agent responsible for classifying user intent"""
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
        self.intent_patterns = INTENT_PATTERNS
    
    async def classify(self, text: str) -> Dict[str, Any]:
        """Classify user intent from input text"""
        
        # First, try rule-based classification
        rule_based = self._classify_rule_based(text)
        if rule_based and rule_based.get("confidence", 0) > 0.8:
            return rule_based
        
        # Fallback to LLM-based classification
        try:
            llm_based = await self._classify_with_llm(text)
            return llm_based
        except Exception as e:
            logger.error(f"LLM intent classification failed: {str(e)}")
            # Fallback to general intent
            return {
                "primary_intent": "general",
                "confidence": 0.5,
                "entities": {},
                "secondary_intents": []
            }
    
    def _classify_rule_based(self, text: str) -> Optional[Dict[str, Any]]:
        """Classify intent using rule-based patterns"""
        
        text_lower = text.lower()
        entities = {}
        matches = []
        
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                if isinstance(pattern, str):
                    if re.search(pattern, text_lower):
                        matches.append((intent, 0.9))
                        break
                elif isinstance(pattern, dict):
                    pattern_type = pattern.get("type")
                    pattern_value = pattern.get("pattern", "")
                    
                    if pattern_type == "regex" and re.search(pattern_value, text_lower):
                        matches.append((intent, 0.9))
                        break
                    elif pattern_type == "entity":
                        entity_value = self._extract_entity(text, pattern)
                        if entity_value:
                            entities[pattern.get("key")] = entity_value
                            matches.append((intent, 0.8))
                            break
        
        if not matches:
            return None
        
        # Sort by confidence
        matches.sort(key=lambda x: x[1], reverse=True)
        primary_intent, confidence = matches[0]
        
        return {
            "primary_intent": primary_intent,
            "confidence": confidence,
            "entities": entities,
            "secondary_intents": [i for i, _ in matches[1:3]]
        }
    
    def _extract_entity(self, text: str, pattern: Dict[str, Any]) -> Optional[str]:
        """Extract entity from text using pattern"""
        pattern_value = pattern.get("pattern", "")
        match = re.search(pattern_value, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            if groups:
                return groups[0].strip()
        return None
    
    async def _classify_with_llm(self, text: str) -> Dict[str, Any]:
        """Classify intent using LLM"""
        
        prompt = f"""
        Classify the following user query into one of these intents:
        - legal_explanation: User wants explanation of law/legal concept
        - procedure_guidance: User wants step-by-step procedure
        - complaint_drafting: User wants to draft a complaint
        - fir_guidance: User wants guidance on filing FIR
        - authority_finder: User wants to find government office/authority
        - rti_guidance: User wants RTI-related guidance
        - consumer_complaint: User wants consumer complaint guidance
        - labour_law: User wants labour law guidance
        - domestic_violence: User wants Domestic Violence Act guidance
        - general: Other or unclear intent
        
        User Query: "{text}"
        
        Also extract any entities like:
        - state
        - district
        - authority_type (court/police/consumer/labour)
        - act_name (Consumer Protection Act, RTI Act, etc.)
        
        Return as JSON with fields: primary_intent, confidence (0-1), entities, secondary_intents
        """
        
        response = await self.llm_service.generate_response(
            prompt=prompt,
            temperature=0.1,
            max_tokens=500
        )
        
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return result
        except Exception as e:
            logger.error(f"Failed to parse LLM intent response: {str(e)}")
        
        # Default fallback
        return {
            "primary_intent": "general",
            "confidence": 0.5,
            "entities": {},
            "secondary_intents": []
        }