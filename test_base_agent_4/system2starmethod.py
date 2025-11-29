import sys
import requests
import json
from pathlib import Path

class LMStudioLLM:
    def __init__(self, base_url="http://localhost:1234/v1", model="qwen2.5-coder-14b-instruct", temperature=0.3):
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
    
    def invoke(self, messages):
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        elif isinstance(messages, list) and len(messages) > 0:
            if isinstance(messages[0], dict):
                pass
            else:
                formatted = []
                for msg in messages:
                    if hasattr(msg, 'type') and hasattr(msg, 'content'):
                        role = "assistant" if msg.type == "ai" else "user"
                        formatted.append({"role": role, "content": msg.content})
                    else:
                        formatted.append({"role": "user", "content": str(msg)})
                messages = formatted
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": 4000
        }
        
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            result = response.json()
            return {"content": result["choices"][0]["message"]["content"]}
        except Exception as e:
            print(f"Error calling LM Studio: {e}")
            raise

def convert_to_star(prompt_text):
    llm = LMStudioLLM()
    
    system_msg = """You are an expert at structuring problem statements.
Convert the user's request into the STAR format (Situation, Task, Action, Result).
Keep it concise and focused on the automation/workflow aspects.
Output ONLY the STAR formatted text."""

    user_msg = f"User Request: {prompt_text}\n\nConvert to STAR format:"
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg}
    ]
    
    response = llm.invoke(messages)
    return response['content']

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python system2starmethod.py <input_file_or_text>")
        sys.exit(1)
        
    input_arg = sys.argv[1]
    
    # Check if input is a file
    if Path(input_arg).exists():
        with open(input_arg, 'r') as f:
            prompt_text = f.read().strip()
    else:
        prompt_text = input_arg
        
    print(f"[INFO] Converting to STAR format: {prompt_text[:50]}...")
    
    try:
        star_output = convert_to_star(prompt_text)
        
        output_path = Path(__file__).parent / "star_output.txt"
        with open(output_path, 'w') as f:
            f.write(star_output)
            
        print(f"[SUCCESS] STAR output saved to {output_path}")
        print("-" * 40)
        print(star_output)
        print("-" * 40)
        
    except Exception as e:
        print(f"[ERROR] Failed to convert to STAR: {e}")
        sys.exit(1)
