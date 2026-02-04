"""
LLM interface for Qwen models via DashScope
Following Principle 1: No fine-tuning, using general-purpose Qwen models
"""
import json
from typing import List, Dict, Any, Optional
import dashscope
from dashscope import Generation
import config
from prompts import get_enhanced_system_prompt


class QwenLLM:
    """Interface to Qwen models via DashScope"""

    def __init__(self, model: str = None, temperature: float = None):
        self.model = model or config.QWEN_MODEL
        self.temperature = temperature or config.QWEN_TEMPERATURE
        dashscope.api_key = config.DASHSCOPE_API_KEY

    def generate(self, messages: List[Dict[str, str]],
                 temperature: Optional[float] = None,
                 max_tokens: Optional[int] = 4000) -> Dict[str, Any]:
        """
        Generate response from Qwen model

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Override default temperature
            max_tokens: Maximum tokens to generate

        Returns:
            Dict with 'success', 'content', and optional 'error'
        """
        try:
            response = Generation.call(
                model=self.model,
                messages=messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens,
                result_format='message'
            )

            if response.status_code == 200:
                content = response.output.choices[0].message.content
                return {
                    "success": True,
                    "content": content,
                    "usage": response.usage
                }
            else:
                return {
                    "success": False,
                    "error": f"API error: {response.code} - {response.message}"
                }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def generate_with_tools(self, messages: List[Dict[str, str]],
                           tools_description: str,
                           temperature: Optional[float] = None) -> Dict[str, Any]:
        """
        Generate response with tool calling capability

        The model will be instructed to output JSON with tool calls
        """
        # Use enhanced system prompt
        tool_system_msg = get_enhanced_system_prompt(tools_description)

        # Prepend tool system message
        enhanced_messages = [
            {"role": "system", "content": tool_system_msg}
        ] + messages

        return self.generate(enhanced_messages, temperature=temperature)

    def parse_action(self, response_text: str) -> Optional[Dict[str, Any]]:
        """
        Parse action from model response

        Returns:
            Dict with 'thought', 'action', 'action_input' or None if parsing fails
        """
        try:
            # Try to find JSON in the response
            response_text = response_text.strip()

            # Handle markdown code blocks
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                if end == -1:
                    end = len(response_text)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                if end == -1:
                    end = len(response_text)
                response_text = response_text[start:end].strip()

            # Try to find JSON object in text
            # Look for { ... } pattern
            if not response_text.startswith('{'):
                start = response_text.find('{')
                if start != -1:
                    response_text = response_text[start:]

            if not response_text.endswith('}'):
                # Find the last }
                end = response_text.rfind('}')
                if end != -1:
                    response_text = response_text[:end+1]

            # Parse JSON
            action = json.loads(response_text)

            # Validate structure
            if "action" in action and "action_input" in action:
                return action

            return None

        except json.JSONDecodeError as e:
            # Try to fix common JSON errors
            try:
                # Remove trailing commas
                fixed_text = response_text.replace(',}', '}').replace(',]', ']')
                action = json.loads(fixed_text)
                if "action" in action and "action_input" in action:
                    return action
            except:
                pass
            return None
        except Exception as e:
            return None


# Create global LLM instance
llm = QwenLLM()
