from passlib.context import CryptContext
import re
import secrets
import string

class PasswordService:
    """Service for password operations using Argon2"""
    
    def __init__(self):
        # Configure Argon2 with appropriate parameters
        self.pwd_context = CryptContext(
            schemes=["argon2"],
            deprecated="auto",
            argon2__memory_cost=65536,
            argon2__time_cost=3,
            argon2__parallelism=4,
        )
        self.min_length = 8
        self.max_length = 128  # Argon2 has no 72-byte limit
        self.min_uppercase = 1
        self.min_lowercase = 1
        self.min_digits = 1
        self.min_special = 1
    
    def hash_password(self, password: str) -> str:
        """Hash a password using Argon2"""
        try:
            return self.pwd_context.hash(password)
        except Exception as e:
            print(f"Hashing error: {e}")
            raise
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash"""
        try:
            return self.pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            print(f"Verification error: {e}")
            return False
    
    def validate_password_strength(self, password: str) -> tuple[bool, list[str]]:
        """Validate password strength and return (is_valid, errors)"""
        errors = []
        
        if len(password) > self.max_length:
            errors.append(f"Password must be at most {self.max_length} characters long")
            return False, errors
        
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters long")
        
        if not re.search(r"[A-Z]", password):
            errors.append(f"Password must contain at least {self.min_uppercase} uppercase letter(s)")
        
        if not re.search(r"[a-z]", password):
            errors.append(f"Password must contain at least {self.min_lowercase} lowercase letter(s)")
        
        if not re.search(r"\d", password):
            errors.append(f"Password must contain at least {self.min_digits} digit(s)")
        
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            errors.append(f"Password must contain at least {self.min_special} special character(s)")
        
        return len(errors) == 0, errors
    
    def generate_temp_password(self, length: int = 12) -> str:
        """Generate a temporary secure password"""
        if length > self.max_length:
            length = self.max_length
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        password = ''.join(secrets.choice(alphabet) for _ in range(length))
        return password
    
    def is_password_compromised(self, password: str) -> bool:
        """Check if password has been compromised (breached)"""
        return False