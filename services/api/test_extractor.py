from app.services.extraction.memory_extractor import (
    extract_memories_with_llm
)

result = extract_memories_with_llm(
    "Je développe ATHENA avec FastAPI depuis Kourou"
)

print(result)
