"""
Complaint Template Agent — Production-grade template management system.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │          ComplaintAgent (Singleton)                             │
  ├─────────────────────────────────────────────────────────────────┤
  │  Registry (template_id → Template)  ←──  JSON files on disk    │
  │  Cache (LRU, size configurable)     ←──  Hot templates in RAM  │
  │  Validator (per-field rules)        ←──  Regex / length / type │
  │  Translator (multilingual resolver) ←──  en / ta support       │
  │  LLM Draft Generator                ←──  Calls LLMService      │
  └─────────────────────────────────────────────────────────────────┘

Key design decisions:
  1. Template files are loaded lazily into an in-memory registry.
  2. A simple LRU cache keeps frequently accessed templates hot.
  3. Field validation is driven entirely by each template's JSON schema.
  4. Adding a new template = placing a .json file in data/templates/.
  5. The registry is immutable at runtime (no reloads); restart to pick up
     new templates.  (Hot-reload can be added later via watchdog.)

Raises:
  TemplateNotFoundError   — unknown template_id
  FieldValidationError    — one or more fields failed validation
  AgentError              — generic agent failure
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────
#  Custom exceptions
# ──────────────────────────────────────────────────────────────────────


class TemplateNotFoundError(LookupError):
    """Raised when a requested template_id does not exist in the registry."""

    def __init__(self, template_id: str) -> None:
        self.template_id = template_id
        super().__init__(f"Template not found: {template_id!r}")


class FieldValidationError(ValueError):
    """Raised when user-supplied fields fail template validation rules."""

    def __init__(self, field_key: str, message: str) -> None:
        self.field_key = field_key
        super().__init__(f"Validation error for field {field_key!r}: {message}")


class AgentError(RuntimeError):
    """Generic agent error (e.g. LLM call failure, I/O error)."""
    pass


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class Template:
    """An immutable view of a loaded complaint template."""
    template_id: str
    version: str
    title: Dict[str, str]  # language → text
    description: Dict[str, str]
    complaint_type: str
    authority: Dict[str, Any]
    legal_sections: Dict[str, List[str]]
    required_fields: List[Dict[str, Any]]
    optional_fields: List[Dict[str, Any]]
    documents_required: List[Dict[str, Any]]
    placeholders: Dict[str, Any]
    sample_text: Dict[str, str]
    language_support: Dict[str, Any]
    metadata: Dict[str, Any]
    raw: Dict[str, Any] = field(repr=False)  # full original JSON


@dataclass
class ValidationResult:
    """Result of validating user-supplied details against a template."""
    is_valid: bool
    errors: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────
#  LRU Cache (simple OrderedDict-based, not thread-safe by itself)
# ──────────────────────────────────────────────────────────────────────


class LRUCache:
    """Minimal least-recently-used cache with a maximum size."""

    def __init__(self, maxsize: int = 128) -> None:
        self._data: OrderedDict[str, Any] = OrderedDict()
        self._maxsize = maxsize

    def get(self, key: str) -> Optional[Any]:
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key: str, value: Any) -> None:
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = value
        if len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()


# ──────────────────────────────────────────────────────────────────────
#  Main Agent
# ──────────────────────────────────────────────────────────────────────


class ComplaintAgent:
    """
    Complaint template loading, validation, caching, and LLM-assisted drafting.

    Usage::

        agent = ComplaintAgent(llm_service)
        template = await agent.get_template("consumer_complaint", language="ta")
        errors = agent.validate_fields("consumer_complaint", user_details)
        draft = await agent.draft("consumer_complaint", user_details, "ta")
    """

    # Default directory where JSON template files live
    DEFAULT_TEMPLATES_DIR = Path("data/templates")

    # File-name → internal template_id mapping
    TEMPLATE_FILE_MAP: Dict[str, str] = {
        "consumer_complaint.json": "consumer_complaint",
        "police_complaint.json": "police_complaint",
        "cyber_crime.json": "cyber_crime",
        "rti_application.json": "rti_application",
        "domestic_violence.json": "domestic_violence",
        "labour_complaint.json": "labour_complaint",
        "women_safety.json": "women_safety",
        "property_dispute.json": "property_dispute",
        "electricity_complaint.json": "electricity_complaint",
        "water_complaint.json": "water_complaint",
        "municipality_complaint.json": "municipality_complaint",
        "revenue_complaint.json": "revenue_complaint",
        "bank_complaint.json": "bank_complaint",
        "employment_complaint.json": "employment_complaint",
    }

    def __init__(
        self,
        llm_service: LLMService,
        templates_dir: Optional[Path] = None,
        cache_size: int = 64,
    ) -> None:
        self._llm_service = llm_service
        self._templates_dir = templates_dir or self.DEFAULT_TEMPLATES_DIR
        self._cache = LRUCache(maxsize=cache_size)

        # Registry: template_id → Template (built once at init)
        self._registry: Dict[str, Template] = {}
        self._loaded = False

        logger.info(
            "ComplaintAgent initialised (templates_dir=%s, cache_size=%d)",
            self._templates_dir, cache_size,
        )

    # ── Public API ──────────────────────────────────────────────────

    def list_available_types(self) -> List[Dict[str, Any]]:
        """
        Return a summary of every loaded template.

        Useful for populating a "What kind of complaint?" dropdown in the UI.
        """
        self._ensure_loaded()
        result = []
        for tid, tmpl in self._registry.items():
            result.append({
                "template_id": tid,
                "title": tmpl.title,
                "description": tmpl.description,
                "complaint_type": tmpl.complaint_type,
                "version": tmpl.version,
                "language_support": tmpl.language_support,
                "category": tmpl.metadata.get("category", "other"),
                "complexity": tmpl.metadata.get("complexity", "medium"),
                "estimated_time_minutes": tmpl.metadata.get("estimated_time_minutes", 30),
                "tags": tmpl.metadata.get("tags", []),
            })
        return result

    async def get_template(
        self,
        template_id: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Get a localised template for the given *template_id*.

        Returns a dictionary with title, description, fields, placeholders,
        legal sections, documents, etc. — all in the requested *language*.
        Cached in LRU for subsequent calls.
        """
        self._ensure_loaded()
        cache_key = f"{template_id}:{language}"

        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        template = self._registry.get(template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)

        localised = self._localise(template, language)
        self._cache.put(cache_key, localised)
        return localised

    def validate_fields(
        self,
        template_id: str,
        details: Dict[str, Any],
    ) -> ValidationResult:
        """
        Validate user-supplied *details* against the template's field rules.

        Checks:
          - Required fields are present and non-empty.
          - String length constraints (min_length / max_length).
          - Regex patterns (phone, email, etc.).
          - Select / multiselect options are valid values.
          - Numeric ranges.
        """
        self._ensure_loaded()
        template = self._registry.get(template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)

        errors: List[Dict[str, str]] = []
        warnings: List[str] = []

        all_fields = template.required_fields + template.optional_fields

        for field_def in all_fields:
            key = field_def["key"]
            value = details.get(key)
            validation = field_def.get("validation", {})
            field_label = field_def.get("label", {}).get("en", key)

            # ── Required check ──────────────────────────────────────
            if field_def in template.required_fields:
                if value is None or (isinstance(value, str) and not value.strip()):
                    errors.append({
                        "field": key,
                        "message": f"{field_label} is required",
                    })
                    continue

            if value is None or (isinstance(value, str) and not value.strip()):
                continue  # optional, empty → skip further checks

            # ── Type-specific checks ─────────────────────────────────
            field_type = field_def.get("type", "text")

            if field_type in ("text", "textarea", "email", "tel", "url"):
                str_val = str(value)

                if "min_length" in validation and len(str_val) < validation["min_length"]:
                    errors.append({
                        "field": key,
                        "message": (
                            f"{field_label} must be at least "
                            f"{validation['min_length']} characters"
                        ),
                    })
                if "max_length" in validation and len(str_val) > validation["max_length"]:
                    errors.append({
                        "field": key,
                        "message": (
                            f"{field_label} must be at most "
                            f"{validation['max_length']} characters"
                        ),
                    })
                if "pattern" in validation:
                    pattern = validation["pattern"]
                    if not re.match(pattern, str_val):
                        err_msg = validation.get("error_message", {})
                        msg = err_msg.get("en", f"{field_label} format is invalid")
                        errors.append({"field": key, "message": msg})

            elif field_type == "number":
                try:
                    num = float(value)
                    if "min" in validation and num < validation["min"]:
                        errors.append({
                            "field": key,
                            "message": f"{field_label} must be ≥ {validation['min']}",
                        })
                    if "max" in validation and num > validation["max"]:
                        errors.append({
                            "field": key,
                            "message": f"{field_label} must be ≤ {validation['max']}",
                        })
                except (ValueError, TypeError):
                    errors.append({
                        "field": key,
                        "message": f"{field_label} must be a number",
                    })

            elif field_type == "select":
                options = field_def.get("options", [])
                if value not in options:
                    errors.append({
                        "field": key,
                        "message": f"{field_label} must be one of: {', '.join(options)}",
                    })

            elif field_type == "multiselect":
                if isinstance(value, list):
                    options = field_def.get("options", [])
                    invalid = [v for v in value if v not in options]
                    if invalid:
                        errors.append({
                            "field": key,
                            "message": f"Invalid {field_label} values: {', '.join(invalid)}",
                        })
                else:
                    errors.append({
                        "field": key,
                        "message": f"{field_label} must be a list",
                    })

            elif field_type == "boolean":
                if not isinstance(value, bool):
                    errors.append({
                        "field": key,
                        "message": f"{field_label} must be true or false",
                    })

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    async def draft(
        self,
        complaint_type: str,
        details: Dict[str, Any],
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Draft a complaint using the template and LLM.

        1. Resolves template_id from complaint_type (if needed).
        2. Validates fields (raises on failure).
        3. Generates a structured legal draft via the LLM.
        4. Returns draft text + citations.
        """
        self._ensure_loaded()

        # Map complaint_type → template_id if needed
        template_id = self._resolve_template_id(complaint_type)

        # Validate fields before doing any LLM work
        validation = self.validate_fields(template_id, details)
        if not validation.is_valid:
            raise FieldValidationError(
                "multiple_fields",
                "Field validation failed: " + "; ".join(
                    e["message"] for e in validation.errors
                ),
            )

        template = self._registry.get(template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)

        # Get localised title / description for the prompt
        localised = self._localise(template, language)
        filled_placeholders = self._fill_placeholders(template, details)

        # Generate draft via LLM
        try:
            draft_text = await self._generate_draft(
                template=template,
                localised=localised,
                filled_placeholders=filled_placeholders,
                details=details,
                language=language,
            )
        except Exception as exc:
            logger.exception("LLM draft generation failed")
            raise AgentError(f"Draft generation failed: {exc}") from exc

        # Collect citations from the template
        citations = self._build_citations(template, language)

        return {
            "template_id": template_id,
            "complaint_type": template.complaint_type,
            "draft": draft_text,
            "citations": citations,
            "documents_required": localised.get("documents_required", []),
            "language": language,
        }

    # ── Registry loading ────────────────────────────────────────────

    def _ensure_loaded(self) -> None:
        """Lazy-load all templates from disk on first access."""
        if self._loaded:
            return
        self._load_all_templates()
        self._loaded = True

    def _load_all_templates(self) -> None:
        """Scan the templates directory, load every JSON file."""
        if not self._templates_dir.exists():
            logger.warning(
                "Templates directory %s does not exist; no templates loaded",
                self._templates_dir,
            )
            return

        loaded = 0
        errors = 0
        for filename, template_id in self.TEMPLATE_FILE_MAP.items():
            filepath = self._templates_dir / filename
            if not filepath.exists():
                logger.warning("Template file %s not found, skipping", filepath)
                continue
            try:
                with open(filepath, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                template = self._parse_template(raw)
                self._registry[template_id] = template
                loaded += 1
                logger.debug("Loaded template %s (v%s)", template_id, template.version)
            except Exception as exc:
                logger.exception("Failed to load template %s: %s", filename, exc)
                errors += 1

        logger.info(
            "Loaded %d templates (%d errors) from %s",
            loaded, errors, self._templates_dir,
        )

        # Also scan for any extra .json files not in our map
        for filepath in self._templates_dir.glob("*.json"):
            if filepath.name not in self.TEMPLATE_FILE_MAP:
                logger.info("Found extra template file: %s (not registered)", filepath.name)

    @staticmethod
    def _parse_template(raw: Dict[str, Any]) -> Template:
        """Convert a raw JSON dict into a validated Template dataclass."""
        return Template(
            template_id=raw.get("template_id", "unknown"),
            version=raw.get("version", "1.0"),
            title=raw.get("title", {"en": "Unnamed"}),
            description=raw.get("description", {"en": ""}),
            complaint_type=raw.get("complaint_type", "other"),
            authority=raw.get("authority", {}),
            legal_sections=raw.get("legal_sections", {"en": []}),
            required_fields=raw.get("required_fields", []),
            optional_fields=raw.get("optional_fields", []),
            documents_required=raw.get("documents_required", []),
            placeholders=raw.get("placeholders", {}),
            sample_text=raw.get("sample_text", {"en": ""}),
            language_support=raw.get("language_support", {"available": ["en"], "default": "en"}),
            metadata=raw.get("metadata", {}),
            raw=raw,
        )

    def _resolve_template_id(self, complaint_type: str) -> str:
        """
        Resolve a user-facing complaint_type string to an internal template_id.

        Supports:
          - Exact match on complaint_type
          - Exact match on template_id
          - Fuzzy prefix match for backward compatibility
        """
        # Direct complaint_type match
        for tid, tmpl in self._registry.items():
            if tmpl.complaint_type == complaint_type:
                return tid

        # Direct template_id match
        if complaint_type in self._registry:
            return complaint_type

        # Fuzzy: if someone says "consumer_complaint" but we only know "consumer"
        for tid, tmpl in self._registry.items():
            if complaint_type in tid or complaint_type in tmpl.complaint_type:
                return tid

        raise TemplateNotFoundError(complaint_type)

    # ── Localisation ────────────────────────────────────────────────

    def _localise(self, template: Template, language: str) -> Dict[str, Any]:
        """
        Return a dict with all user-facing fields resolved to *language*.
        Falls back to "en" for any key that is missing in the requested language.
        """
        available = template.language_support.get("available", ["en"])
        lang = language if language in available else "en"

        def _localise_dict(d: Dict[str, Any], key: str) -> Any:
            """Resolve a possibly language-keyed field."""
            if isinstance(d.get(key), dict):
                # It's a language-keyed field: { "en": "...", "ta": "..." }
                return d[key].get(lang) or d[key].get("en")
            return d.get(key)

        return {
            "template_id": template.template_id,
            "title": _localise_dict(template.__dict__, "title"),
            "description": _localise_dict(template.__dict__, "description"),
            "complaint_type": template.complaint_type,
            "authority": {
                "name": _localise_dict(template.authority, "name")
                if isinstance(template.authority.get("name"), dict)
                else template.authority.get("name"),
                "department": _localise_dict(template.authority, "department")
                if isinstance(template.authority.get("department"), dict)
                else template.authority.get("department"),
                "jurisdiction": _localise_dict(template.authority, "jurisdiction")
                if isinstance(template.authority.get("jurisdiction"), dict)
                else template.authority.get("jurisdiction"),
            },
            "legal_sections": template.legal_sections.get(lang, template.legal_sections.get("en", [])),
            "required_fields": [
                {**f, "label": _localise_dict(f, "label")} for f in template.required_fields
            ],
            "optional_fields": [
                {**f, "label": _localise_dict(f, "label")} for f in template.optional_fields
            ],
            "documents_required": [
                {**d, "label": _localise_dict(d, "label")} for d in template.documents_required
            ],
            "placeholders": {
                k: {
                    **v,
                    "description": _localise_dict(v, "description") if isinstance(v.get("description"), dict) else v.get("description"),
                }
                for k, v in template.placeholders.items()
            },
            "sample_text": template.sample_text.get(lang, template.sample_text.get("en", "")),
            "language_support": template.language_support,
            "metadata": template.metadata,
        }

    # ── Placeholder filling ─────────────────────────────────────────

    def _fill_placeholders(
        self, template: Template, details: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Replace template placeholders (``{{key}}``) with user-supplied values.
        Missing values are left as-is (e.g. ``[missing_key]``).
        """
        filled = {}
        for key in template.placeholders:
            value = details.get(key)
            if value is not None:
                filled[key] = str(value)
            else:
                filled[key] = f"[{key}]"
        return filled

    # ── LLM draft generation ────────────────────────────────────────

    async def _generate_draft(
        self,
        template: Template,
        localised: Dict[str, Any],
        filled_placeholders: Dict[str, str],
        details: Dict[str, Any],
        language: str,
    ) -> str:
        """
        Build a prompt and call the LLM to generate a formal complaint draft.
        """
        # Construct the prompt
        prompt = f"""You are a legal drafting assistant specialised in Indian law.

TASK: Generate a formal {localised['title']} in {language.upper()}.

TEMPLATE STRUCTURE:
Title: {localised['title']}
Complaint Type: {localised['complaint_type']}
Description: {localised['description']}

LEGAL SECTIONS REFERENCED:
{chr(10).join('- ' + s for s in localised.get('legal_sections', []))}

USER PROVIDED DETAILS:
{json.dumps(details, indent=2, ensure_ascii=False)}

PLACEHOLDER VALUES:
{json.dumps(filled_placeholders, indent=2, ensure_ascii=False)}

INSTRUCTIONS:
1. Write a complete, formal complaint document using the template structure.
2. Replace all placeholders with the user-provided values where available.
3. Maintain formal and respectful legal language throughout.
4. Reference the applicable legal sections where relevant.
5. Do NOT add information not provided by the user or template.
6. Output ONLY the complaint content - no explanations, no notes.
7. Write entirely in {language.upper()}.
8. Format as a proper legal document with addressee, subject, body, and signature.
"""
        system_prompt = (
            "You are a legal drafting assistant specialising in Indian law. "
            "You create accurate, properly formatted legal documents based on templates. "
            "You never add legal advice or unverified information. "
            "You write only in the language requested by the user."
        )

        response = await self._llm_service.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.3,
            max_tokens=3000,
        )

        return response.strip()

    # ── Citations ───────────────────────────────────────────────────

    def _build_citations(self, template: Template, language: str) -> List[Dict[str, str]]:
        """Build citation objects from template legal_sections."""
        sections = template.legal_sections.get(language, template.legal_sections.get("en", []))
        citations = []
        for section in sections:
            # Parse "Act Name — Section X: Description" into structured parts
            parts = section.split(" — ", 1)
            if len(parts) == 2:
                act, rest = parts
                citations.append({
                    "act": act.strip(),
                    "section": rest.strip(),
                    "reference": section,
                })
            else:
                citations.append({"act": "", "section": "", "reference": section})
        return citations

    # ── Lifecycle ───────────────────────────────────────────────────

    async def reload(self) -> int:
        """
        Force a full reload of all templates from disk.
        Clears registry and cache. Returns number of templates loaded.
        """
        self._registry.clear()
        self._cache.clear()
        self._loaded = False
        self._ensure_loaded()
        return len(self._registry)

    @property
    def template_count(self) -> int:
        """Number of templates currently in the registry."""
        self._ensure_loaded()
        return len(self._registry)

    @property
    def available_languages(self) -> List[str]:
        """Union of all languages across all loaded templates."""
        self._ensure_loaded()
        langs: set = set()
        for tmpl in self._registry.values():
            langs.update(tmpl.language_support.get("available", ["en"]))
        return sorted(langs)