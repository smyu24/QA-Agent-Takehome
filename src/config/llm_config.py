from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
import os
import json

class LLMConfig(BaseModel):
    """Configuration for LLM providers using LangGraph's init_chat_model"""
    provider: str = Field(default="anthropic", description="Provider name for init_chat_model")
    model: str = Field(default="claude-sonnet-4-20250514", description="Model name")
    api_key: Optional[str] = Field(default=None, description="API key (uses env var if None)")
    
    max_tokens: int = Field(default=1000)
    temperature: float = Field(default=0.7)
    
    # Provider-specific settings
    configurable_fields: Dict[str, Any] = Field(default_factory=dict, description="LangGraph configurable fields")
    
    planner_model: Optional[str] = None
    executor_model: Optional[str] = None
    supervisor_model: Optional[str] = None
    
    # Vision settings
    vision_enabled: bool = True
    vision_model: Optional[str] = None
    
    # Retry settings
    retry_on_error: bool = True
    max_retries: int = 3
    
    class Config:
        extra = "allow"
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Load config from environment variables"""
        provider = os.getenv("LLM_PROVIDER", "anthropic")
        
        default_models = {
            "anthropic": "claude-sonnet-4-20250514",
            "openai": "gpt-4o",
            "google_genai": "gemini-2.5-flash",
            "ollama": "llama3.2",
        }
        
        return cls(
            provider=provider,
            model=os.getenv("LLM_MODEL", default_models.get(provider, "claude-sonnet-4-20250514")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "1000")),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        )
    
    @classmethod
    def from_file(cls, path: str) -> "LLMConfig":
        """Load config from JSON file"""
        with open(path, "r") as f:
            data = json.load(f)
        return cls(**data)
    
    def to_file(self, path: str):
        """Save config to JSON file"""
        with open(path, "w") as f:
            json.dump(self.model_dump(), f, indent=2)
    
    def get_model_for_role(self, role: str) -> str:
        """Get specific model for a role (planner, executor, supervisor)"""
        role_model = getattr(self, f"{role}_model", None)
        return role_model or self.model
    
    def get_api_key_env_var(self) -> str:
        """Get the appropriate environment variable name for API key"""
        env_vars = {
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
            "google_genai": "GOOGLE_API_KEY",
            "ollama": None
        }
        return env_vars.get(self.provider, "ANTHROPIC_API_KEY")
    
    def to_init_chat_model_kwargs(self, role: str = "default") -> Dict[str, Any]:
        """Convert config to kwargs for init_chat_model()"""
        model = self.get_model_for_role(role)
        
        kwargs = {
            "model": model,
            "model_provider": self.provider,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        
        if self.api_key:
            kwargs["api_key"] = self.api_key
        elif self.provider != "ollama":
            env_var = self.get_api_key_env_var()
            if env_var and os.getenv(env_var):
                kwargs["api_key"] = os.getenv(env_var)
        
        if self.configurable_fields:
            kwargs["configurable_fields"] = self.configurable_fields
        
        return kwargs

PRESET_CONFIGS = {
    "local": LLMConfig(
        provider="ollama",
        model="llama3.2:3b",
        temperature=0.7,
        max_tokens=1000,
    ),
    "openai": LLMConfig(
        provider="openai",
        model="gpt-4o",
        temperature=0.7,
        max_tokens=1000,
    ),
    "google": LLMConfig(
        provider="google_genai",
        model="gemini-2.5-flash",
        temperature=0.7,
        max_tokens=1200,
    ),
    "multi_model": LLMConfig(
        provider="anthropic",
        planner_model="claude-opus-4-20250514",
        executor_model="claude-sonnet-4-20250514",
        supervisor_model="claude-sonnet-4-20250514",
        temperature=0.7,
        max_tokens=1000,
    ),
}

def get_preset_config(preset_name: str) -> LLMConfig:
    """Get a preset configuration"""
    if preset_name not in PRESET_CONFIGS:
        raise ValueError(
            f"Unknown preset: {preset_name}. "
            f"Available: {list(PRESET_CONFIGS.keys())}"
        )
    return PRESET_CONFIGS[preset_name]