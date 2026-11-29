"""
Ollama Client - Interface to local LLM via Ollama API
"""

import json
import requests
from typing import Optional, List, Dict, Any


class OllamaClient:
    """Client for interacting with Ollama local LLM server."""
    
    def __init__(
        self, 
        base_url: str = "http://localhost:11434",
        model: str = "deepseek-coder:6.7b",
        timeout: int = 300  # 5 minutes for large files
    ):
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = timeout
    
    def generate(self, prompt: str, system: Optional[str] = None) -> str:
        """
        Generate a response from the LLM.
        
        Args:
            prompt: The user prompt
            system: Optional system prompt
            
        Returns:
            The LLM's response text
        """
        messages = []
        
        if system:
            messages.append({"role": "system", "content": system})
        
        messages.append({"role": "user", "content": prompt})
        
        return self.chat(messages)
    
    def chat(self, messages: List[Dict[str, str]]) -> str:
        """
        Send a chat completion request.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            
        Returns:
            The assistant's response text
        """
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                },
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            return data.get("message", {}).get("content", "")
            
        except requests.exceptions.ConnectionError:
            raise ConnectionError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Make sure Ollama is running: 'ollama serve'"
            )
        except requests.exceptions.Timeout:
            raise TimeoutError(
                f"Ollama request timed out after {self.timeout}s. "
                "The model might be loading or the request is too complex."
            )
        except Exception as e:
            raise RuntimeError(f"Ollama API error: {e}")
    
    def is_available(self) -> bool:
        """Check if Ollama server is available."""
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=5
            )
            return response.status_code == 200
        except:
            return False
    
    def has_model(self) -> bool:
        """Check if the configured model is available."""
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=5
            )
            if response.status_code != 200:
                return False
            
            data = response.json()
            models = [m.get("name", "") for m in data.get("models", [])]
            
            # Check exact match or partial match (model:tag format)
            return any(
                self.model == m or self.model in m or m.startswith(self.model.split(":")[0])
                for m in models
            )
        except:
            return False
    
    def pull_model(self) -> bool:
        """
        Pull/download the model if not available.
        This is a blocking operation that can take several minutes.
        
        Returns:
            True if successful, False otherwise
        """
        print(f"📥 Pulling model {self.model}... (this may take 5-10 minutes)")
        
        try:
            response = requests.post(
                f"{self.base_url}/api/pull",
                json={"name": self.model},
                stream=True,
                timeout=600  # 10 minute timeout for download
            )
            
            # Stream the response to show progress
            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        status = data.get("status", "")
                        if "pulling" in status or "downloading" in status:
                            # Show download progress
                            completed = data.get("completed", 0)
                            total = data.get("total", 0)
                            if total > 0:
                                pct = (completed / total) * 100
                                print(f"   Progress: {pct:.1f}%", end="\r")
                    except json.JSONDecodeError:
                        pass
            
            print(f"\n✅ Model {self.model} ready!")
            return True
            
        except Exception as e:
            print(f"\n❌ Failed to pull model: {e}")
            return False
    
    def ensure_ready(self) -> bool:
        """
        Ensure Ollama is running and model is available.
        
        Returns:
            True if ready, False otherwise
        """
        if not self.is_available():
            print("❌ Ollama is not running!")
            print("   Start it with: ollama serve")
            return False
        
        if not self.has_model():
            print(f"⚠️  Model {self.model} not found, pulling...")
            return self.pull_model()
        
        print(f"✅ Ollama ready with model: {self.model}")
        return True


# Quick test
if __name__ == "__main__":
    client = OllamaClient()
    
    if client.ensure_ready():
        print("\nTesting generation...")
        response = client.generate(
            "Write a Python function that checks if a number is prime. Keep it simple.",
            system="You are a helpful coding assistant. Be concise."
        )
        print(f"Response:\n{response}")
    else:
        print("Ollama not ready!")
