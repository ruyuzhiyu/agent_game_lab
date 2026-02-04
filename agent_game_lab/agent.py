"""
ReAct Agent Implementation
Following Principle 1: Dynamic Generalization over Static Mapping
Following Principle 5: Robust Self-Correction Loop
"""
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path
import config
from llm import llm
from tools import tool_registry
from answer_processing import post_process_answer, validate_answer_format


# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOGS_DIR / 'agent.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class ReActAgent:
    """
    ReAct (Reasoning + Acting) Agent
    Implements iterative reasoning with tool use
    """

    def __init__(self, max_iterations: int = None, max_history_turns: int = 10):
        self.max_iterations = max_iterations or config.MAX_ITERATIONS
        self.max_history_turns = max_history_turns  # Keep only recent N turns
        self.llm = llm
        self.tool_registry = tool_registry
        self.conversation_history = []
        self.iteration_count = 0

    def reset(self):
        """Reset agent state"""
        self.conversation_history = []
        self.iteration_count = 0

    def _trim_conversation_history(self):
        """Trim conversation history to prevent context overflow"""
        if len(self.conversation_history) <= self.max_history_turns:
            return

        # Keep system message (first) and recent turns
        system_msg = self.conversation_history[0] if self.conversation_history else None
        recent_msgs = self.conversation_history[-self.max_history_turns:]

        if system_msg and system_msg.get("role") == "system":
            self.conversation_history = [system_msg] + recent_msgs
        else:
            self.conversation_history = recent_msgs

        logger.info(f"Trimmed conversation history to {len(self.conversation_history)} messages")

    def run(self, question: str, question_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Run the agent on a question

        Args:
            question: The question to answer
            question_id: Optional question ID for trace metadata

        Returns:
            Dict with 'answer', 'success', 'iterations', and 'trace'
        """
        self.reset()
        logger.info(f"Starting agent on question: {question[:100]}...")

        # Initialize trace with metadata
        start_time = time.time()
        start_timestamp = datetime.now().isoformat()
        
        trace = {
            "metadata": {
                "question_id": question_id,
                "question": question,
                "start_time": start_timestamp,
                "agent_config": {
                    "max_iterations": self.max_iterations,
                    "max_history_turns": self.max_history_turns,
                    "model": self.llm.model,
                    "temperature": self.llm.temperature
                }
            },
            "steps": []
        }

        # Initialize conversation
        self.conversation_history = [
            {"role": "user", "content": f"Question: {question}\n\nPlease solve this step by step using the available tools."}
        ]

        for iteration in range(self.max_iterations):
            self.iteration_count = iteration + 1
            logger.info(f"Iteration {self.iteration_count}/{self.max_iterations}")

            # Trim conversation history to prevent context overflow
            self._trim_conversation_history()

            # Start step timing
            step_start_time = time.time()
            step_timestamp = datetime.now().isoformat()

            # Get model response
            llm_start_time = time.time()
            response = self.llm.generate_with_tools(
                messages=self.conversation_history,
                tools_description=self.tool_registry.get_tools_description()
            )
            llm_duration_ms = (time.time() - llm_start_time) * 1000

            if not response["success"]:
                logger.error(f"LLM error: {response.get('error')}")
                end_time = time.time()
                step_duration_ms = (end_time - step_start_time) * 1000
                trace["steps"].append({
                    "step": self.iteration_count,
                    "timestamp": step_timestamp,
                    "type": "llm_error",
                    "error": response.get('error'),
                    "timing": {
                        "llm_call_ms": llm_duration_ms,
                        "total_ms": step_duration_ms
                    }
                })
                trace["metadata"]["end_time"] = datetime.now().isoformat()
                trace["metadata"]["total_duration_ms"] = (end_time - start_time) * 1000
                trace["metadata"]["success"] = False
                trace["metadata"]["error"] = f"LLM error: {response.get('error')}"
                return {
                    "success": False,
                    "error": f"LLM error: {response.get('error')}",
                    "iterations": self.iteration_count,
                    "trace": trace
                }

            response_text = response["content"]
            logger.info(f"Model response: {response_text[:200]}...")

            # Extract token usage if available
            token_usage = None
            if "usage" in response and response["usage"]:
                usage = response["usage"]
                token_usage = {
                    "input_tokens": getattr(usage, 'input_tokens', None) or getattr(usage, 'prompt_tokens', None),
                    "output_tokens": getattr(usage, 'output_tokens', None) or getattr(usage, 'completion_tokens', None),
                    "total_tokens": getattr(usage, 'total_tokens', None)
                }

            # Parse action from response
            action = self.llm.parse_action(response_text)

            if action is None:
                # If we can't parse action, ask model to reformat
                logger.warning("Could not parse action, asking for reformatting")
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response_text
                })
                self.conversation_history.append({
                    "role": "user",
                    "content": "Please provide your response in the correct JSON format with 'thought', 'action', and 'action_input' fields."
                })
                step_duration_ms = (time.time() - step_start_time) * 1000
                trace["steps"].append({
                    "step": self.iteration_count,
                    "timestamp": step_timestamp,
                    "type": "parse_error",
                    "llm_response": {
                        "raw": response_text,
                        "tokens": token_usage
                    },
                    "timing": {
                        "llm_call_ms": llm_duration_ms,
                        "total_ms": step_duration_ms
                    }
                })
                continue

            thought = action.get("thought", "")
            action_name = action.get("action", "")
            action_input = action.get("action_input", {})

            logger.info(f"Thought: {thought}")
            logger.info(f"Action: {action_name}")
            logger.info(f"Action Input: {action_input}")

            # Create step entry
            step_entry = {
                "step": self.iteration_count,
                "timestamp": step_timestamp,
                "thought": thought,
                "action": action_name,
                "action_input": action_input,
                "llm_response": {
                    "raw": response_text,
                    "parsed": action,
                    "tokens": token_usage
                },
                "timing": {
                    "llm_call_ms": llm_duration_ms
                }
            }
            trace["steps"].append(step_entry)

            # Check if finished
            if action_name == "finish":
                answer = action_input.get("answer", "")

                # Post-process answer
                original_answer = answer
                answer = post_process_answer(answer, question)

                if answer != original_answer:
                    logger.info(f"Answer post-processed: '{original_answer}' -> '{answer}'")
                    step_entry["answer_post_processing"] = {
                        "original": original_answer,
                        "processed": answer
                    }

                # Validate format
                is_valid, error_msg = validate_answer_format(answer, question)
                if not is_valid:
                    logger.warning(f"Answer format validation failed: {error_msg}")
                    # Give agent one chance to fix it
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": response_text
                    })
                    self.conversation_history.append({
                        "role": "user",
                        "content": f"Format validation failed: {error_msg}. Please provide the answer in the correct format."
                    })
                    step_duration_ms = (time.time() - step_start_time) * 1000
                    step_entry["type"] = "format_validation_failed"
                    step_entry["error"] = error_msg
                    step_entry["answer"] = answer
                    step_entry["timing"]["total_ms"] = step_duration_ms
                    continue

                # Success - update trace metadata
                end_time = time.time()
                total_duration_ms = (end_time - start_time) * 1000
                step_duration_ms = (end_time - step_start_time) * 1000
                
                step_entry["answer"] = answer
                step_entry["timing"]["total_ms"] = step_duration_ms
                
                trace["metadata"]["end_time"] = datetime.now().isoformat()
                trace["metadata"]["total_duration_ms"] = total_duration_ms
                trace["metadata"]["success"] = True
                trace["metadata"]["final_answer"] = answer

                logger.info(f"Agent finished with answer: {answer}")
                return {
                    "success": True,
                    "answer": answer,
                    "iterations": self.iteration_count,
                    "trace": trace
                }

            # Execute tool
            tool_start_time = time.time()
            tool = self.tool_registry.get_tool(action_name)
            if tool is None:
                logger.warning(f"Unknown tool: {action_name}")
                observation = f"Error: Unknown tool '{action_name}'. Available tools: {', '.join(self.tool_registry.list_tools())}"
                tool_duration_ms = (time.time() - tool_start_time) * 1000
            else:
                try:
                    tool_function = tool["function"]
                    observation = tool_function(**action_input)
                    tool_duration_ms = (time.time() - tool_start_time) * 1000
                    logger.info(f"Tool result: {str(observation)[:200]}...")
                except Exception as e:
                    import traceback
                    tool_duration_ms = (time.time() - tool_start_time) * 1000
                    logger.error(f"Tool execution error: {str(e)}")
                    observation = {
                        "success": False,
                        "error": f"Tool execution error: {str(e)}",
                        "stack_trace": traceback.format_exc()
                    }

            step_duration_ms = (time.time() - step_start_time) * 1000
            step_entry["observation"] = observation
            step_entry["timing"]["tool_execution_ms"] = tool_duration_ms
            step_entry["timing"]["total_ms"] = step_duration_ms

            # Add to conversation history
            self.conversation_history.append({
                "role": "assistant",
                "content": response_text
            })
            self.conversation_history.append({
                "role": "user",
                "content": f"Observation: {json.dumps(observation, ensure_ascii=False)}\n\nWhat's your next step?"
            })

        # Max iterations reached
        end_time = time.time()
        total_duration_ms = (end_time - start_time) * 1000
        trace["metadata"]["end_time"] = datetime.now().isoformat()
        trace["metadata"]["total_duration_ms"] = total_duration_ms
        trace["metadata"]["success"] = False
        trace["metadata"]["error"] = f"Max iterations ({self.max_iterations}) reached"
        
        logger.warning(f"Max iterations ({self.max_iterations}) reached without answer")
        return {
            "success": False,
            "error": f"Max iterations ({self.max_iterations}) reached",
            "iterations": self.iteration_count,
            "trace": trace
        }

    def save_trace(self, trace: Dict[str, Any], output_path: Path):
        """
        Save execution trace to file
        
        Args:
            trace: Trace dictionary with metadata and steps
            output_path: Path to save trace file
        """
        # Calculate statistics if steps exist
        if "steps" in trace and trace["steps"]:
            steps = trace["steps"]
            total_steps = len(steps)
            
            # Calculate timing statistics
            step_times = [s.get("timing", {}).get("total_ms", 0) for s in steps if "timing" in s]
            llm_times = [s.get("timing", {}).get("llm_call_ms", 0) for s in steps if "timing" in s]
            tool_times = [s.get("timing", {}).get("tool_execution_ms", 0) for s in steps if "timing" in s and "tool_execution_ms" in s.get("timing", {})]
            
            # Count tool usage
            tool_usage = {}
            for step in steps:
                if "action" in step and step["action"] != "finish":
                    tool_name = step["action"]
                    tool_usage[tool_name] = tool_usage.get(tool_name, 0) + 1
            
            # Calculate token statistics
            total_tokens = 0
            total_input_tokens = 0
            total_output_tokens = 0
            for step in steps:
                if "llm_response" in step and step["llm_response"].get("tokens"):
                    tokens = step["llm_response"]["tokens"]
                    if tokens.get("total_tokens"):
                        total_tokens += tokens["total_tokens"]
                    if tokens.get("input_tokens"):
                        total_input_tokens += tokens["input_tokens"]
                    if tokens.get("output_tokens"):
                        total_output_tokens += tokens["output_tokens"]
            
            trace["statistics"] = {
                "total_steps": total_steps,
                "avg_step_time_ms": sum(step_times) / len(step_times) if step_times else 0,
                "avg_llm_time_ms": sum(llm_times) / len(llm_times) if llm_times else 0,
                "avg_tool_time_ms": sum(tool_times) / len(tool_times) if tool_times else 0,
                "slowest_step": max(step_times) if step_times else 0,
                "tool_usage": tool_usage,
                "token_usage": {
                    "total_tokens": total_tokens,
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens
                }
            }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(trace, f, indent=2, ensure_ascii=False)
        logger.info(f"Trace saved to {output_path}")
