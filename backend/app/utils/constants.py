# Intent patterns for rule-based classification
INTENT_PATTERNS = {
    "legal_explanation": [
        "what is",
        "explain",
        "meaning of",
        "define",
        "difference between",
        "what are the rights",
        "what does section"
    ],
    "procedure_guidance": [
        "how to",
        "procedure for",
        "steps to",
        "process of",
        "guide to",
        "how do i"
    ],
    "complaint_drafting": [
        "draft complaint",
        "write complaint",
        "complain about",
        "complaint letter",
        "format of complaint"
    ],
    "fir_guidance": [
        "fir",
        "police complaint",
        "file a case",
        "police report",
        "criminal complaint"
    ],
    "authority_finder": [
        "where to",
        "which office",
        "which authority",
        "government office",
        "government department",
        "officer",
        "contact"
    ],
    "rti_guidance": [
        "rti",
        "right to information",
        "information act",
        "rti application"
    ],
    "consumer_complaint": [
        "consumer",
        "product complaint",
        "service complaint",
        "consumer court",
        "consumer protection"
    ],
    "labour_law": [
        "labour",
        "employee",
        "worker",
        "wages",
        "salary",
        "termination"
    ],
    "domestic_violence": [
        "domestic violence",
        "protection from violence",
        "domestic abuse"
    ]
}

# Common legal acts and their sections
LEGAL_CITATIONS = {
    "ipc": {
        "name": "Indian Penal Code, 1860",
        "sections": {
            "354": "Assault or criminal force to woman with intent to outrage her modesty",
            "420": "Cheating and dishonestly inducing delivery of property",
            "499": "Defamation"
        }
    },
    "bnss": {
        "name": "Bharatiya Nagarik Suraksha Sanhita, 2023",
        "sections": {
            "173": "Power to arrest by police officer",
            "189": "Discharge of accused"
        }
    },
    "cpc": {
        "name": "Code of Civil Procedure, 1908",
        "sections": {
            "10": "Stay of suit",
            "13": "Foreign judgement"
        }
    }
}

# Government authority types
AUTHORITY_TYPES = {
    "court": "Courts and Tribunals",
    "police": "Police Stations",
    "consumer": "Consumer Forums",
    "labour": "Labour Departments",
    "rti": "Public Information Offices",
    "municipal": "Municipal Corporation",
    "district": "District Administration"
}

# Language codes
SUPPORTED_LANGUAGES = {
    "en": "English",
    "ta": "Tamil"
}

# Response status codes
RESPONSE_STATUS = {
    "SUCCESS": "success",
    "ERROR": "error",
    "PARTIAL": "partial",
    "UNAUTHORIZED": "unauthorized",
    "FORBIDDEN": "forbidden",
    "NOT_FOUND": "not_found",
    "RATE_LIMIT": "rate_limit",
    "VALIDATION": "validation_error"
}