import os, re, json
from pathlib import Path
import fitz            # PyMuPDF
import docx2txt

def extract_text_from_file(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        text = []
        with fitz.open(str(path)) as doc:
            for page in doc:
                text.append(page.get_text("text"))
        return "\n".join(text)
    if path.suffix.lower() == ".docx":
        return docx2txt.process(str(path)) or ""
    # txt or fallback
    return path.read_text(encoding="utf-8", errors="ignore")

def extract_json_from_response(s):
    """Try to safely extract JSON array/object from LLM response text."""
    # Remove code block markers like ```json ... ```
    s = s.strip()
    s = re.sub(r"^```(?:json)?", "", s)
    s = re.sub(r"```$", "", s)

    # Try to find JSON inside response
    m = re.search(r"(\{.*\}|\[.*\])", s, re.S)
    if not m:
        raise ValueError(f"No JSON found in model response. Got: {s[:200]}...")
    jtext = m.group(1)

    try:
        return json.loads(jtext)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}\nExtracted text: {jtext[:500]}")
