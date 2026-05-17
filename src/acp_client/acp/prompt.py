import base64
from pathlib import Path
from typing import Any

from acp import schema as acp_schema

from acp_client.prompt.extract import extract_paths_from_prompt
from acp_client.prompt.resource import load_resource, ResourceError


def build(project_path: Path, prompt: str) -> list[Any]:
    """Build the prompt structure and extract paths with the @ syntax.

    Args:
        project_path: The project root.
        prompt: The prompt text.

    Returns:
        A list of content blocks.
    """
    prompt_content: list[Any] = []

    prompt_content.append(acp_schema.TextContentBlock(text=prompt, type="text"))
    for path, _, _ in extract_paths_from_prompt(prompt):
        if path.endswith("/"):
            continue
        try:
            resource = load_resource(project_path, Path(path))
        except ResourceError:
            # TODO: How should this be handled?
            continue
        uri = f"file://{resource.path.absolute().resolve()}"
        if resource.text is not None:
            prompt_content.append(
                acp_schema.EmbeddedResourceContentBlock(
                    type="resource",
                    resource=acp_schema.TextResourceContents(
                        uri=uri,
                        text=resource.text,
                        mime_type=resource.mime_type,
                    ),
                )
            )
        elif resource.data is not None:
            prompt_content.append(
                acp_schema.EmbeddedResourceContentBlock(
                    type="resource",
                    resource=acp_schema.BlobResourceContents(
                        uri=uri,
                        blob=base64.b64encode(resource.data).decode("utf-8"),
                        mime_type=resource.mime_type,
                    ),
                )
            )

    return prompt_content
