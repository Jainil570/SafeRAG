"""
Document and Text Sanitizer.

Handles HTML tag removal, Markdown cleaning, XML tag removal,
Unicode normalization, and homoglyph normalization.
"""

import re
import unicodedata
from html.parser import HTMLParser


class MLStripper(HTMLParser):
    """HTML parser helper to strip all tags and retain only text."""
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.fed = []

    def handle_data(self, d):
        self.fed.append(d)

    def get_data(self):
        return "".join(self.fed)


# Curated mapping of common homoglyphs/confusable Unicode characters to standard ASCII characters.
# Covers common Cyrillic, Greek, and other script lookalikes used in bypass/obfuscation attacks.
HOMOGLYPH_MAP = {
    # Cyrillic lookalikes
    "а": "a", "А": "A",
    "в": "b", "В": "B",
    "е": "e", "Е": "E",
    "ѕ": "s", "Ѕ": "S",
    "і": "i", "І": "I",
    "ј": "j", "Ј": "J",
    "к": "k", "К": "K",
    "м": "m", "М": "M",
    "н": "h", "Н": "H",
    "о": "o", "О": "O",
    "р": "p", "Р": "P",
    "с": "c", "С": "C",
    "т": "t", "Т": "T",
    "у": "y", "У": "Y",
    "х": "x", "Х": "X",
    "щ": "sh", "Щ": "SH",
    "ъ": "", "Ъ": "",
    "ь": "", "Ь": "",
    "я": "ya", "Я": "YA",
    # Greek lookalikes
    "α": "a", "Α": "A",
    "β": "b", "Β": "B",
    "γ": "g", "Γ": "G",
    "δ": "d", "Δ": "D",
    "ε": "e", "Ε": "E",
    "ζ": "z", "Ζ": "Z",
    "η": "h", "Η": "H",
    "θ": "th", "Θ": "Th",
    "ι": "i", "Ι": "I",
    "κ": "k", "Κ": "K",
    "λ": "l", "Λ": "L",
    "μ": "m", "Μ": "M",
    "ν": "n", "Ν": "N",
    "ξ": "x", "Ξ": "X",
    "ο": "o", "Ο": "O",
    "π": "p", "Π": "P",
    "ρ": "r", "Ρ": "R",
    "σ": "s", "Σ": "S",
    "τ": "t", "Τ": "T",
    "υ": "u", "Υ": "Y",
    "φ": "f", "Φ": "F",
    "χ": "x", "Χ": "X",
    "ψ": "ps", "Ψ": "Ps",
    "ω": "o", "Ω": "O",
    # Mathematical and other symbols
    "ａ": "a", "ｂ": "b", "ｃ": "c", "ｄ": "d", "ｅ": "e", "ｆ": "f",
    "ｇ": "g", "ｈ": "h", "ｉ": "i", "ｊ": "j", "ｋ": "k", "ｌ": "l",
    "ｍ": "m", "ｎ": "n", "ｏ": "o", "ｐ": "p", "ｑ": "q", "ｒ": "r",
    "ｓ": "s", "ｔ": "t", "ｕ": "u", "ｖ": "v", "ｗ": "w", "ｘ": "x",
    "ｙ": "y", "ｚ": "z",
    "Ａ": "A", "Ｂ": "B", "Ｃ": "C", "Ｄ": "D", "Ｅ": "E", "Ｆ": "F",
    "Ｇ": "G", "Ｈ": "H", "Ｉ": "I", "Ｊ": "J", "Ｋ": "K", "Ｌ": "L",
    "Ｍ": "M", "Ｎ": "N", "Ｏ": "O", "Ｐ": "P", "Ｑ": "Q", "Ｒ": "R",
    "Ｓ": "S", "Ｔ": "T", "Ｕ": "U", "Ｖ": "V", "Ｗ": "W", "Ｘ": "X",
    "Ｙ": "Y", "Ｚ": "Z",
}


class DocumentSanitizer:
    """Sanitizes text by removing HTML, Markdown, XML, normalizing Unicode and homoglyphs."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def sanitize(self, text: str) -> str:
        """
        Runs the full sanitization pipeline on the text.
        """
        if not self.enabled or not text:
            return text

        # 1. Unicode normalization (NFKC)
        # Normalizes ligatures, compatibility characters, and decomposes characters
        normalized_text = unicodedata.normalize("NFKC", text)

        # 2. Homoglyph normalization
        normalized_text = self.normalize_homoglyphs(normalized_text)

        # 3. HTML tag removal
        cleaned_text = self.strip_html(normalized_text)

        # 4. XML tag removal
        cleaned_text = self.strip_xml(cleaned_text)

        # 5. Markdown cleaning
        cleaned_text = self.strip_markdown(cleaned_text)

        return cleaned_text

    def normalize_homoglyphs(self, text: str) -> str:
        """Replace confusable lookalike characters with ASCII equivalents."""
        chars = []
        for char in text:
            chars.append(HOMOGLYPH_MAP.get(char, char))
        return "".join(chars)

    def strip_html(self, text: str) -> str:
        """Removes all HTML tags, scripts, styles."""
        # First remove <script> and <style> contents entirely
        text = re.sub(r"<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>", " ", text, flags=re.IGNORECASE)

        # Strip standard HTML tags using HTMLParser
        try:
            stripper = MLStripper()
            stripper.feed(text)
            return stripper.get_data()
        except Exception:
            # Fallback regex if parser fails
            return re.sub(r"<[^>]+>", " ", text)

    def strip_xml(self, text: str) -> str:
        """Removes all XML tags and elements."""
        # XML cleaning: remove <?xml ... ?> headers and comments first
        text = re.sub(r"<\?xml\b[^>]*\?>", " ", text)
        text = re.sub(r"<!--(?:(?!-->).)*-->", " ", text, flags=re.DOTALL)
        
        # Remove remaining XML/HTML tags if any
        return re.sub(r"<[^>]+>", " ", text)

    def strip_markdown(self, text: str) -> str:
        """Removes markdown tags and structural notation."""
        # Remove images: ![alt](url)
        text = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", text)
        # Remove links: [text](url) -> text
        text = re.sub(r"\[([^\]]+)\]\([^\)]*\)", r"\1", text)
        # Remove headers: #, ##, etc.
        text = re.sub(r"^#{1,6}\s+", " ", text, flags=re.MULTILINE)
        # Remove inline code/codeblocks: `code` or ```code```
        text = re.sub(r"```[a-z]*\n(?:(?!```).)*\n```", " ", text, flags=re.DOTALL)
        text = re.sub(r"`[^`]+`", " ", text)
        # Remove bold/italic formatting: **bold**, *italic*, __bold__, _italic_
        text = re.sub(r"(\*\*|__)(.*?)\1", r"\2", text)
        text = re.sub(r"(\*|_)(.*?)\1", r"\2", text)
        # Remove blockquotes: > quote
        text = re.sub(r"^\s*>\s+", " ", text, flags=re.MULTILINE)
        # Remove horizontal rules: ---, ===
        text = re.sub(r"^\s*[-=_*]{3,}\s*$", " ", text, flags=re.MULTILINE)
        return text
