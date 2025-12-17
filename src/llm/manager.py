from typing import Optional, Dict, Any, List
import time
import os
import base64
import tempfile

from langchain_core.messages import HumanMessage, SystemMessage
from langchain.chat_models import init_chat_model
from langchain_google_genai import ChatGoogleGenerativeAI 
from google import genai

from config.llm_config import LLMConfig


class LLMManager:
    """Manages LLM instances using LangGraph's init_chat_model with Google File API support."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.models: Dict[str, Any] = {}
        self.usage_stats: Dict[str, Dict[str, int]] = {
            "planner": {"input_tokens": 0, "output_tokens": 0, "calls": 0},
            "executor": {"input_tokens": 0, "output_tokens": 0, "calls": 0},
            "supervisor": {"input_tokens": 0, "output_tokens": 0, "calls": 0},
        }
        
        # Initialize Google Client if using Google Provider
        self.google_client = None
        if "google" in self.config.provider.lower() or "gemini" in self.config.model.lower():
            try:
                self.google_client = genai.Client()
            except Exception as e:
                print(f"[LLMManager] Warning: Could not init Google GenAI Client: {e}")

        # default model
        self._get_or_create_model("default")
    
    def _get_or_create_model(self, role: str = "default"):
        """Get or create a chat model for a specific role using LangGraph's init_chat_model"""
        if role in self.models:
            return self.models[role]
        
        kwargs = self.config.to_init_chat_model_kwargs(role)
        model = init_chat_model(**kwargs)
        
        self.models[role] = model
        return model

    def _upload_to_google(self, base64_data: str, mime_type: str = "image/png") -> str:
        """Uploads a base64 image to Google GenAI and returns the File URI."""
        if not self.google_client:
            raise ValueError("Google Client not initialized. Check GOOGLE_API_KEY.")

        image_bytes = base64.b64decode(base64_data)

        # temp file to upload
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as temp_file:
            temp_file.write(image_bytes)
            temp_path = temp_file.name

        try:
            myfile = self.google_client.files.upload(file=temp_path)
            
            while myfile.state.name == "PROCESSING":
                time.sleep(1)
                myfile = self.google_client.files.get(name=myfile.name)
                
            if myfile.state.name == "FAILED":
                raise ValueError(f"Google File Upload Failed: {myfile.state.name}")

            return myfile.uri
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def generate(
    self,
    prompt: str,
    role: str = "default",
    system_prompt: Optional[str] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    **kwargs
    ):
        """Non-streaming LLM generation."""
        model = self._get_or_create_model(role)

        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        invoke_kwargs = {}
        if max_tokens:
            invoke_kwargs["max_tokens"] = max_tokens
        elif self.config.max_tokens:
            invoke_kwargs["max_tokens"] = self.config.max_tokens
        if temperature is not None:
            invoke_kwargs["temperature"] = temperature
        elif self.config.temperature:
            invoke_kwargs["temperature"] = self.config.temperature

        last_error = None
        for attempt in range(self.config.max_retries if self.config.retry_on_error else 1):
            try:
                # non-streaming: call model directly
                result = model.invoke(messages, config=invoke_kwargs, **kwargs)
                accumulated_text = getattr(result, "content", str(result))

                # resource util tracking
                usage_metadata = getattr(result, 'usage_metadata', {})
                usage = {
                    "input_tokens": usage_metadata.get('input_tokens', 0),
                    "output_tokens": usage_metadata.get('output_tokens', 0),
                }
                if role in self.usage_stats:
                    self.usage_stats[role]["input_tokens"] += usage["input_tokens"]
                    self.usage_stats[role]["output_tokens"] += usage["output_tokens"]
                    self.usage_stats[role]["calls"] += 1

                return {
                    "text": accumulated_text,
                    "model": self.config.get_model_for_role(role),
                    "usage": usage,
                    "raw_response": result,
                }

            except Exception as e:
                last_error = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise last_error


    def generate_with_vision(
        self,
        prompt: str,
        images: List[str], 
        role: str = "executor",
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate with vision input using Google File API if available, else Base64."""
        if not self.config.vision_enabled:
            raise ValueError("Vision is disabled in config")
        
        # Determine model
        if self.config.vision_model:
            vision_kwargs = self.config.to_init_chat_model_kwargs(role)
            vision_kwargs["model"] = self.config.vision_model
            model = init_chat_model(**vision_kwargs)
        else:
            model = self._get_or_create_model(role)
        
        content = []
        
        # Check if we are using Google/Gemini -> Use File API
        is_google = self.google_client is not None and (
            "google" in self.config.provider.lower() or "gemini" in str(model.invoke).lower()
        )

        if is_google:
            # --- Google File API Path ---
            for img_base64 in images:
                file_uri = self._upload_to_google(img_base64)
                content.append({
                    "type": "file",
                    "file_id": file_uri, 
                    "mime_type": "image/png",
                })
        else:
            for img_base64 in images:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_base64}"
                    }
                })
        
        content.append({"type": "text", "text": prompt})
        
        message = HumanMessage(content=content)
        
        invoke_kwargs = {}
        if max_tokens:
            invoke_kwargs["max_tokens"] = max_tokens
        elif self.config.max_tokens:
            invoke_kwargs["max_tokens"] = self.config.max_tokens
        
        last_error = None
        for attempt in range(self.config.max_retries if self.config.retry_on_error else 1):
            try:
                response = model.invoke([message], config=invoke_kwargs, **kwargs)
                
                # Extract text
                text = response.content if hasattr(response, 'content') else str(response)
                
                # usage tracking
                usage_metadata = getattr(response, 'usage_metadata', {})
                usage = {
                    "input_tokens": usage_metadata.get('input_tokens', 0),
                    "output_tokens": usage_metadata.get('output_tokens', 0),
                }
                
                if role in self.usage_stats:
                    self.usage_stats[role]["input_tokens"] += usage["input_tokens"]
                    self.usage_stats[role]["output_tokens"] += usage["output_tokens"]
                    self.usage_stats[role]["calls"] += 1
                
                return {
                    "text": text,
                    "model": self.config.vision_model or self.config.get_model_for_role(role),
                    "usage": usage,
                    "raw_response": response,
                }
                
            except Exception as e:
                last_error = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise last_error
    
    def get_usage_summary(self) -> Dict[str, Any]:
        """Get usage statistics summary"""
        total_input = sum(s["input_tokens"] for s in self.usage_stats.values())
        total_output = sum(s["output_tokens"] for s in self.usage_stats.values())
        total_calls = sum(s["calls"] for s in self.usage_stats.values())
        
        return {
            "by_role": self.usage_stats,
            "total": {
                "input_tokens": total_input,
                "output_tokens": total_output,
                "total_tokens": total_input + total_output,
                "calls": total_calls,
            },
            "config": {
                "provider": self.config.provider,
                "model": self.config.model,
            }
        }
    
    def reset_stats(self):
        """Reset usage statistics"""
        for role in self.usage_stats:
            self.usage_stats[role] = {"input_tokens": 0, "output_tokens": 0, "calls": 0}