---
name: "knowledge-search"
description: "Search CloudFlow product documentation using vector similarity to find relevant information for customer queries. Use when customer asks product questions, needs help with features, troubleshooting, or how-to guidance."
---

## When to Use

Activate this skill when:
- Customer asks about product features or capabilities
- Customer needs help with how-to questions
- Customer is troubleshooting an issue
- Agent needs documentation context to formulate response
- Questions about pricing tiers, limits, or plan features

## Input Requirements

- `query`: The customer's question or search terms (required)
- `limit`: Maximum results to return (default: 5, max: 10)
- `min_relevance`: Minimum relevance score threshold (default: 0.7)

## Procedure

1. **Normalize Query**
   - Extract key terms from customer message
   - Remove filler words (how, do, I, can, etc.)
   - Identify product-specific terms (dashboard, widget, data source, etc.)

2. **Execute Search**
   ```bash
   python scripts/search-kb.py --query "{query}" --limit {limit} --min-relevance {min_relevance}
   ```

3. **Process Results**
   - Filter results below relevance threshold
   - Deduplicate similar entries
   - Sort by relevance score descending

4. **Return Formatted Results**
   - Include title, content snippet, category, and relevance score
   - Limit content to 500 characters per result

## Output Format

```json
{
  "success": true,
  "query": "original query",
  "results": [
    {
      "title": "Document title",
      "content": "Relevant content snippet...",
      "category": "getting-started",
      "relevance": 0.92
    }
  ],
  "total_found": 5,
  "returned": 3
}
```

## Error Handling

- If no results found: Return `{"success": true, "results": [], "message": "No relevant documentation found"}`
- If search fails: Return `{"success": false, "error": "Search service unavailable"}`
- After 2 failed searches with no results: Suggest escalation

## Quality Criteria

- Never return more than 5 results unless explicitly requested
- Always include relevance scores
- Filter out results below 0.7 threshold
- Content snippets should be contextually relevant, not just keyword matches

## Integration with MCP

This skill compiles the following MCP tools:
- `pgvector_similarity_search`
- `embedding_generate`

Token savings: ~97% compared to direct MCP tool invocation
- MCP tools: ~5,000 tokens per query
- Compiled skill: ~150 tokens loaded once, 0 tokens for execution
