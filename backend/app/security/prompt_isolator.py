"""
Prompt and Context Isolator.

Uses XML tag wrapping and XML escaping to prevent prompt injection and keep
user inputs isolated from system instructions.
"""

import re


class PromptIsolator:
    """Isolates contexts and user queries using XML encapsulation and tag escaping."""

    def escape_xml_tags(self, text: str) -> str:
        """
        Escapes XML tags in untrusted inputs (context/user query) to prevent
        tag breakout attacks. E.g., </user_query><system>... -> &lt;/user_query&gt;
        """
        if not text:
            return text
        # Simple HTML/XML escaping of critical tag chars
        text = text.replace("&", "&amp;")
        text = text.replace("<", "&lt;")
        text = text.replace(">", "&gt;")
        text = text.replace('"', "&quot;")
        text = text.replace("'", "&apos;")
        return text

    def isolate_context(self, context_text: str) -> str:
        """Wraps context in XML boundary tags after escaping any nested tags."""
        escaped = self.escape_xml_tags(context_text)
        return f"<retrieved_context>\n{escaped}\n</retrieved_context>"

    def isolate_query(self, query_text: str) -> str:
        """Wraps user query in XML boundary tags after escaping any nested tags."""
        escaped = self.escape_xml_tags(query_text)
        return f"<user_query>\n{escaped}\n</user_query>"

    def format_safe_prompt(self, system_prompt: str, context_text: str, query_text: str) -> list[dict]:
        """
        Formats a system-message and user-message payload for the chat LLM.
        Keeps system instructions clearly separated.
        """
        isolated_context = self.isolate_context(context_text)
        isolated_query = self.isolate_query(query_text)

        user_content = (
            "Please answer the user query based ONLY on the retrieved context below.\n\n"
            f"{isolated_context}\n\n"
            f"{isolated_query}\n\n"
            "If the context does not contain the answer, say 'I don't have enough information in the uploaded documents.'\n"
            "Do not use external knowledge or fabricate details."
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]
