from app.ingestion import chunk_text


def test_chunk_text_preserves_content_and_overlap():
    paragraphs = [f"Paragraph {index} " + ("useful evidence " * 15) for index in range(8)]
    chunks = chunk_text("\n\n".join(paragraphs), target_chars=420, overlap_chars=60)

    assert len(chunks) > 2
    assert all(len(chunk) < 540 for chunk in chunks)
    assert "Paragraph 0" in chunks[0]
    assert "Paragraph 7" in chunks[-1]


def test_chunk_text_ignores_blank_lines():
    assert chunk_text("\n\n  \n") == []
