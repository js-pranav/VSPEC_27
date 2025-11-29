import requests
import json
import re
import sys
import time
from pathlib import Path

# LMStudioLLM Class (Copied from langchain_agentfactory.py)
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
        
        response = requests.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        result = response.json()
        return {"content": result["choices"][0]["message"]["content"]}

def extract_json_from_response(response_text):
    """Extract JSON from LLM response with multiple fallback strategies"""
    
    # Strategy 1: Try direct JSON parse
    try:
        return json.loads(response_text.strip())
    except:
        pass
    
    # Strategy 2: Remove markdown code blocks
    cleaned = re.sub(r'```json\s*|\s*```', '', response_text)
    try:
        return json.loads(cleaned.strip())
    except:
        pass
    
    # Strategy 3: Find JSON object with regex
    json_pattern = r'\{[\s\S]*\}'
    matches = re.findall(json_pattern, response_text)
    for match in matches:
        try:
            return json.loads(match)
        except:
            continue
    
    # Strategy 4: Extract between first { and last }
    start = response_text.find('{')
    end = response_text.rfind('}')
    if start != -1 and end != -1:
        try:
            return json.loads(response_text[start:end+1])
        except:
            pass
    
    raise ValueError(f"Could not extract valid JSON from response: {response_text[:200]}...")

def validate_ba_op_json(data):
    """Validate that generated JSON has required structure"""
    if 'workflow_metadata' not in data:
        raise ValueError("Missing required key: workflow_metadata")
    if 'agents' not in data:
        raise ValueError("Missing required key: agents")
    if 'orchestration' not in data:
        raise ValueError("Missing required key: orchestration")
        
    metadata = data['workflow_metadata']
    required_meta = ['workflow_id', 'domain', 'selected_architecture']
    for key in required_meta:
        if key not in metadata:
            raise ValueError(f"Missing required metadata key: {key}")
    
    if not isinstance(data['agents'], list) or len(data['agents']) == 0:
        raise ValueError("agents must be a non-empty list")
    
    for i, agent in enumerate(data['agents']):
        agent_required = ['agent_id', 'agent_name', 'position', 'identity', 'tools', 'interface']
        for key in agent_required:
            if key not in agent:
                raise ValueError(f"Agent {i} missing required key: {key}")
    
    return True

def main():
    print("[INFO] Starting Base Agent 4...")
    
    # Check LM Studio connection
    try:
        response = requests.get("http://localhost:1234/v1/models")
        response.raise_for_status()
        print("[SUCCESS] LM Studio is running")
    except:
        print("[ERROR] LM Studio not running! Start it and load Qwen model.")
        sys.exit(1)

    # Initialize LLM
    llm = LMStudioLLM(
        base_url="http://localhost:1234/v1",
        model="qwen2.5-coder-14b-instruct",
        temperature=0.3
    )

    # Read STAR input
    star_file = Path(__file__).parent / "star_output.txt"
    if not star_file.exists():
        print(f"[ERROR] STAR output file not found: {star_file}")
        print("Run system2starmethod.py first.")
        sys.exit(1)
        
    with open(star_file, 'r') as f:
        star_formatted_prompt = f.read().strip()
        
    print(f"[INFO] Read STAR prompt ({len(star_formatted_prompt)} chars)")

    # Construct Prompt
    prompt = f"""You are a workflow design AI. Your task is to create a multi-agent workflow based on the user's request.

USER REQUEST (STAR FORMAT):
{star_formatted_prompt}

CRITICAL INSTRUCTIONS:
1. Analyze the request and determine what agents are needed
2. Each agent should have ONE specific job
3. Common agent types: ResearchAgent, AnalysisAgent, WriterAgent, NotifierAgent, DocumenterAgent, SchedulerAgent
4. Output ONLY valid JSON, nothing else
5. DO NOT include markdown code blocks, explanations, or commentary

REQUIRED JSON STRUCTURE:
{{
  "workflow_metadata": {{
    "workflow_id": "workflow_TIMESTAMP",
    "domain": "Productivity|Research|Communication|Data|Creative",
    "selected_architecture": "Pipeline/Sequential",
    "total_agents": 2
  }},
  "agents": [
    {{
      "agent_id": "agent_1",
      "agent_name": "**AgentName**",
      "position": 1,
      "identity": {{
        "role": "One-line role description",
        "description": "What this agent does"
      }},
      "tools": [
        {{
          "name": "search_web|send_email|create_doc|etc",
          "purpose": "Why this tool is needed"
        }}
      ],
      "interface": {{
        "dependencies": [],
        "outputs_to": ["agent_2"],
        "error_strategy": "retry|skip|fail"
      }}
    }}
  ],
  "orchestration": {{
    "pattern": "Pipeline/Sequential",
    "connections": [
      {{
        "from": "agent_1",
        "to": "agent_2",
        "type": "sequential"
      }}
    ]
  }}
}}

EXAMPLE for "Research electric cars and email me":
{{
  "workflow_metadata": {{
    "workflow_id": "workflow_20241129_001",
    "domain": "Research",
    "selected_architecture": "Pipeline/Sequential",
    "total_agents": 2
  }},
  "agents": [
    {{
      "agent_id": "agent_1",
      "agent_name": "**ResearchAgent**",
      "position": 1,
      "identity": {{
        "role": "Web Research Specialist",
        "description": "Searches for information about electric cars"
      }},
      "tools": [
        {{"name": "search_web", "purpose": "Find latest EV news"}},
        {{"name": "read_url", "purpose": "Extract article content"}}
      ],
      "interface": {{
        "dependencies": [],
        "outputs_to": ["agent_2"],
        "error_strategy": "retry"
      }}
    }},
    {{
      "agent_id": "agent_2",
      "agent_name": "**NotifierAgent**",
      "position": 2,
      "identity": {{
        "role": "Email Sender",
        "description": "Sends research results via email"
      }},
      "tools": [
        {{"name": "send_email", "purpose": "Send summary to user"}}
      ],
      "interface": {{
        "dependencies": ["agent_1"],
        "outputs_to": [],
        "error_strategy": "retry"
      }}
    }}
  ],
  "orchestration": {{
    "pattern": "Pipeline/Sequential",
    "connections": [
      {{
        "from": "agent_1",
        "to": "agent_2",
        "type": "sequential"
      }}
    ]
  }}
}}

NOW CREATE THE WORKFLOW JSON:
"""

    # Generate Workflow
    print("[INFO] Generating workflow...")
    max_retries = 3
    workflow_json = None
    
    for attempt in range(max_retries):
        try:
            response = llm.invoke(prompt)
            workflow_json = extract_json_from_response(response['content'])
            validate_ba_op_json(workflow_json)
            break
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"[ERROR] Failed after {max_retries} attempts: {e}")
                sys.exit(1)
            print(f"[WARN] Attempt {attempt + 1} failed: {e}, retrying...")
            time.sleep(2)

    # Save Output
    output_path = Path(__file__).parent / "BA_op.json"
    with open(output_path, 'w') as f:
        json.dump(workflow_json, f, indent=2)

    print(f"[SUCCESS] Generated BA_op.json successfully")
    print(f"   Workflow ID: {workflow_json['workflow_metadata']['workflow_id']}")
    print(f"   Domain: {workflow_json['workflow_metadata']['domain']}")
    print(f"   Agents: {len(workflow_json['agents'])}")

if __name__ == "__main__":
    main()