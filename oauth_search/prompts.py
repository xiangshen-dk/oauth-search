# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""This module contains utilities for loading agent prompts."""

import pathlib
import re

from .logging_config import get_logger

logger = get_logger(__name__)


def load_prompt_file(
    filename: str,
    variables_to_replace: dict[str, str] | None = None
) -> str:
    """Loads and optionally formats a prompt file from the agent's directory.

    Args:
        filename: The name of the prompt file to load (e.g., 'global_instruction.md')
        variables_to_replace: An optional dictionary where keys are placeholder
            names (without curly braces) and values are the strings to
            substitute. Placeholders in the file should use {{KEY}} format.

    Returns:
        The content of the prompt file, with placeholders replaced if a
        dictionary was provided.

    Raises:
        FileNotFoundError: If the prompt file is not found.
        ValueError: If the loaded prompt is empty.
    """
    try:
        # Get the directory where this module is located
        module_dir = pathlib.Path(__file__).parent.resolve()
        prompt_path = (module_dir / filename).resolve()

        # Security: Ensure the resolved path is within the module directory
        # This prevents directory traversal attacks
        if not prompt_path.is_relative_to(module_dir):
            raise ValueError(
                f"Invalid filename '{filename}': "
                "Path traversal outside module directory is not allowed"
            )

        with open(prompt_path, encoding="utf-8") as file:
            prompt = file.read()

        if not prompt:
            raise ValueError(f"Prompt file '{filename}' is empty or could not be loaded.")

        modified_prompt = prompt
        if variables_to_replace:
            # Use regex to replace all {{KEY}} placeholders in a single pass
            def replace_func(match):
                key = match.group(1)
                return variables_to_replace.get(key, match.group(0))

            modified_prompt = re.sub(r"\{\{(\w+)\}\}", replace_func, prompt)

        logger.info(f"Prompt loaded successfully: {filename}")
        return modified_prompt
    except (FileNotFoundError, ValueError) as e:
        logger.error(f"An error occurred while loading prompt: {filename}. Error: {e}")
        raise
    except Exception as e:
        logger.error(f"An unexpected error occurred while loading prompt: {filename}. Error: {e}")
        raise


def load_global_instruction(agent_version: str) -> str:
    """Load the global instruction prompt with version substitution.

    Args:
        agent_version: The version of the agent to substitute in the prompt.

    Returns:
        The formatted global instruction prompt.
    """
    return load_prompt_file(
        "global_instruction.md",
        variables_to_replace={"AGENT_VERSION": agent_version}
    )


def load_instruction() -> str:
    """Load the instruction prompt.

    Returns:
        The instruction prompt.
    """
    return load_prompt_file("instruction.md")
