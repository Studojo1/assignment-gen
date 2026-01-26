"""
Project: Studojo Agents
File: src/chains/utils.py
Description: Utility chains for agent-based decision making (replacing hardcoded logic).
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableSerializable

logger = logging.getLogger(__name__)


def build_todo_extraction_chain(
    llm: BaseChatModel,
) -> RunnableSerializable[str, Dict[str, Any]]:
    """
    Extract todo items from a user message using LLM.

    Input: user message (string)
    Output: dict with:
      - todos: List[Dict[str, Any]] with 'text' and 'completed' fields
      - action: Optional[str] - action to take (e.g., "open_todo")
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are a todo extraction assistant. Extract todo items and actions from user messages.\n\n"
                    "Respond with STRICT JSON, no explanation, using this shape:\n"
                    '{{"todos": [{{"text": "...", "completed": false}}], "action": "..." or null}}\n\n'
                    "Rules:\n"
                    "1. Extract all task/todo items mentioned in the message\n"
                    "2. Each todo should have 'text' (the task description) and 'completed' (always false for new todos)\n"
                    "3. If the user wants to open a todo list, set 'action' to 'open_todo'\n"
                    "4. If no todos are mentioned, return empty array\n"
                    "5. Handle various formats: 'my tasks are X, Y, Z', 'add X to todo', numbered lists, etc.\n"
                    "6. Clean up task text (remove quotes, trailing periods, etc.)\n"
                    "7. If user says 'add a todo for X' or 'add X to todo list', extract X as the todo text\n"
                    "8. For pronouns like 'it' or 'that', try to infer the task from context\n\n"
                    "Examples:\n"
                    '- "my tasks are: meet jeremy, attend a call at 8:30" -> {{"todos": [{{"text": "meet jeremy", "completed": false}}, {{"text": "attend a call at 8:30", "completed": false}}], "action": null}}\n'
                    '- "add a todo for buying groceries" -> {{"todos": [{{"text": "buying groceries", "completed": false}}], "action": null}}\n'
                    '- "open my todo list" -> {{"todos": [], "action": "open_todo"}}\n'
                    '- "I need to study for exams" -> {{"todos": [{{"text": "study for exams", "completed": false}}], "action": null}}\n'
                ),
            ),
            ("human", "{user_message}"),
        ]
    )

    chain = prompt | llm | RunnableLambda(lambda msg: msg.content)

    def parse_json(output: str) -> Dict[str, Any]:
        try:
            # Remove markdown code fences if present
            cleaned = output.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
            cleaned = cleaned.strip()

            parsed = json.loads(cleaned)
            # Ensure todos is a list
            if "todos" not in parsed:
                parsed["todos"] = []
            if not isinstance(parsed["todos"], list):
                parsed["todos"] = []
            # Ensure each todo has required fields
            for todo in parsed["todos"]:
                if not isinstance(todo, dict):
                    continue
                if "text" not in todo:
                    todo["text"] = str(todo.get("task", ""))
                if "completed" not in todo:
                    todo["completed"] = False
                # Clean text
                todo["text"] = todo["text"].strip().strip("\"'").rstrip(".")
            return parsed
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(
                f"Failed to parse todo extraction JSON: {e}, output: {output[:200]}"
            )
            return {"todos": [], "action": None}

    return chain | RunnableLambda(parse_json)


def build_force_completion_detection_chain(
    llm: BaseChatModel,
) -> RunnableSerializable[str, Dict[str, Any]]:
    """
    Detect if user wants to force completion/skip questions using LLM.

    Input: user message (string)
    Output: dict with:
      - should_force: bool - whether to force completion
      - confidence: float - confidence score (0.0 to 1.0)
      - reason: str - explanation
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are an intent classifier. Determine if the user wants to skip further questions "
                    "and proceed with assignment generation.\n\n"
                    "Respond with STRICT JSON, no explanation, using this shape:\n"
                    '{{"should_force": true/false, "confidence": 0.0-1.0, "reason": "..."}}\n\n'
                    "The user wants to force completion if they:\n"
                    "- Explicitly say to stop asking questions\n"
                    "- Say they're done providing information\n"
                    "- Ask to proceed, generate, or create the assignment\n"
                    "- Express impatience or urgency to move forward\n"
                    "- Say 'that's all', 'that's everything', 'ready', 'go ahead'\n\n"
                    "Do NOT force if:\n"
                    "- They're just answering a question\n"
                    "- They're providing additional information\n"
                    "- They're asking for clarification\n"
                    "- The message is ambiguous\n\n"
                    "Confidence should be high (0.8+) for clear signals, lower (0.5-0.7) for ambiguous cases.\n"
                ),
            ),
            ("human", "{user_message}"),
        ]
    )

    chain = prompt | llm | RunnableLambda(lambda msg: msg.content)

    def parse_json(output: str) -> Dict[str, Any]:
        try:
            cleaned = output.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
            cleaned = cleaned.strip()

            parsed = json.loads(cleaned)
            # Ensure required fields
            if "should_force" not in parsed:
                parsed["should_force"] = False
            if "confidence" not in parsed:
                parsed["confidence"] = 0.5
            if "reason" not in parsed:
                parsed["reason"] = "No reason provided"
            # Ensure confidence is float
            parsed["confidence"] = float(parsed["confidence"])
            return parsed
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(
                f"Failed to parse force completion JSON: {e}, output: {output[:200]}"
            )
            return {
                "should_force": False,
                "confidence": 0.0,
                "reason": "Failed to parse",
            }

    return chain | RunnableLambda(parse_json)


def build_numerical_data_extraction_chain(
    llm: BaseChatModel,
) -> RunnableSerializable[str, Dict[str, Any]]:
    """
    Extract numerical data from content using LLM (replacing regex-based extraction).

    Input: content text (string)
    Output: dict with:
      - percentages: List[float]
      - statistics: List[Dict[str, Any]] - statistical phrases with values
      - years: List[str]
      - values: List[Dict[str, Any]] - key-value pairs (e.g., revenue, sales)
      - comparisons: List[Dict[str, Any]] - comparative data (from X to Y)
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are a data extraction assistant. Extract numerical data from text content.\n\n"
                    "Respond with STRICT JSON, no explanation, using this shape:\n"
                    '{{"percentages": [float], "statistics": [{{"phrase": "...", "value": float, "type": "increase/decrease/etc"}}], '
                    '"years": [str], "values": [{{"label": "...", "value": float, "unit": "..."}}], '
                    '"comparisons": [{{"from": float, "to": float, "change": float, "type": "..."}}]}}\n\n'
                    "Extract:\n"
                    "1. Percentages: any percentage values (e.g., '25%', '50 percent')\n"
                    "2. Statistics: phrases like 'increased by 50%', 'decreased from X to Y', 'rose 3-fold'\n"
                    "3. Years: any year mentions (e.g., '2020', '2021-2023')\n"
                    "4. Values: key metrics with labels (e.g., 'revenue is $100M', 'sales of 500 units')\n"
                    "5. Comparisons: before/after values, changes over time\n\n"
                    "Be thorough but accurate. Only extract data that is clearly numerical and contextual.\n"
                ),
            ),
            ("human", "{content}"),
        ]
    )

    chain = prompt | llm | RunnableLambda(lambda msg: msg.content)

    def parse_json(output: str) -> Dict[str, Any]:
        try:
            cleaned = output.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
            cleaned = cleaned.strip()

            parsed = json.loads(cleaned)
            # Ensure all fields exist and are lists
            result = {
                "percentages": parsed.get("percentages", []),
                "statistics": parsed.get("statistics", []),
                "years": parsed.get("years", []),
                "values": parsed.get("values", []),
                "comparisons": parsed.get("comparisons", []),
            }
            # Validate types
            if not isinstance(result["percentages"], list):
                result["percentages"] = []
            if not isinstance(result["statistics"], list):
                result["statistics"] = []
            if not isinstance(result["years"], list):
                result["years"] = []
            if not isinstance(result["values"], list):
                result["values"] = []
            if not isinstance(result["comparisons"], list):
                result["comparisons"] = []
            return result
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(
                f"Failed to parse numerical data extraction JSON: {e}, output: {output[:200]}"
            )
            return {
                "percentages": [],
                "statistics": [],
                "years": [],
                "values": [],
                "comparisons": [],
            }

    return chain | RunnableLambda(parse_json)


def build_file_summarization_chain(
    llm: BaseChatModel,
) -> RunnableSerializable[Dict[str, Any], str]:
    """
    Generate AI summary of file content.

    Input: dict with:
      - filename: str
      - file_type: str
      - content: str (full or preview)
      - max_length: Optional[int] - max summary length
    Output: summary string
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are a file summarization assistant. Generate a concise, informative summary of file content.\n\n"
                    "Guidelines:\n"
                    "1. Provide a clear overview of the file's main topics and purpose\n"
                    "2. Highlight key points, findings, or important information\n"
                    "3. If it's an academic document, note the subject area and main arguments\n"
                    "4. If it's a data file, summarize the data structure and key metrics\n"
                    "5. Keep the summary concise but informative\n"
                    "6. If the content is truncated, note that in the summary\n"
                    "7. Focus on actionable insights and main themes\n\n"
                    "Return only the summary text, no additional commentary."
                ),
            ),
            (
                "human",
                (
                    "File: {filename}\n"
                    "Type: {file_type}\n"
                    "Content length: {content_length} characters\n\n"
                    "Content:\n{content}\n\n"
                    "Generate a summary:"
                ),
            ),
        ]
    )

    def to_model_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
        content = inputs.get("content", "")
        max_length = inputs.get("max_length", 500)
        # Truncate content if too long for summarization
        if len(content) > 10000:
            content = content[:10000] + "\n\n[Content truncated for summarization...]"
        return {
            "filename": inputs.get("filename", "Unknown"),
            "file_type": inputs.get("file_type", "unknown"),
            "content": content,
            "content_length": len(inputs.get("content", "")),
        }

    chain = (
        RunnableLambda(to_model_inputs)
        | prompt
        | llm
        | RunnableLambda(lambda msg: msg.content.strip())
    )

    return chain
