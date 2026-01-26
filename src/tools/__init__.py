"""
Project: Studojo Agents
File: src/tools/__init__.py
Description: Export all available tools for agent use.
"""

# Import from submodules
from tools.assignment import (
    collect_assignment_input,
    generate_assignment,
    set_agent_llm,
)
from tools.common import (
    generate_formatted_document,
    generate_content_aware_graph,
    generate_matplotlib_graph,
    read_file_content,
    summarize_file,
    search_duckduckgo,
    read_webpage_content,
)

__all__ = [
    # Assignment tools
    "collect_assignment_input",
    "generate_assignment",
    "set_agent_llm",
    # Document tools
    "generate_formatted_document",
    # File tools
    "summarize_file",
    "read_file_content",
    # Graph tools
    "generate_content_aware_graph",
    "generate_matplotlib_graph",
    # Web tools
    "search_duckduckgo",
    "read_webpage_content",
]
