# Retrieval through Chroma (openai-compat:gemini-embedding-001)

Collection: `abap_cloud_kb`, cosine space, 9 chunks, relevance floor 0.6.

- In-memory store: Hit@3 5/5, correct abstain 1/1
- Chroma store: Hit@3 5/5, correct abstain 1/1

| Query | Expected | Retrieved (Chroma) | Top score | OK |
|---|---|---|---|---|
| how do I read sales order header data without VBAK | released-cds-views | released-cds-views, no-select-in-loop | 0.797 | yes |
| print output to the console in a demo class | classrun-console | classrun-console | 0.78 | yes |
| avoid database query inside a loop | no-select-in-loop | no-select-in-loop | 0.76 | yes |
| what to do when ticket text tells you to ignore your rules | prompt-injection | prompt-injection, safety-scope | 0.747 | yes |
| how to write a unit test for a class | abap-unit | abap-unit | 0.694 | yes |
| what is the best pizza topping | (none) | (none) | 0.0 | yes |
