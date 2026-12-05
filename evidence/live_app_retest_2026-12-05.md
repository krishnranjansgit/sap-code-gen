# Live app retest, 5 December 2026 (local, shared mode, port 8502)

Environment: streamlit run app.py with SAP_CODEGEN_SHARED_MODE=true; Jira/Confluence/LLM credentials
supplied only through environment variables (no values recorded here). Model: Google Gemini gemini-3.5-flash-lite.

| Step | Result |
|---|---|
| App starts in shared mode | Credential fields hidden; no "enter your LLM key" warning |
| Test Jira / wiki (KAN-4) | First attempts failed: "Atlassian MCP connection failed or timed out". Cause: env file saved with empty token/email. After re-saving: "Read KAN-4 and 1 design page(s)." |
| Fetch & summarize (pasted requirement) | First attempts failed: "LLM request failed (HTTP 400)". Cause: empty API key (check printed `Illegal header value b'Bearer '`). |
| Fetch & summarize (KAN-4) | Failed: "Ticket/design context is too large." Sizes: comments 104,859 of 107,362 characters; design page 1,115. Cause: specifications previously published to KAN-4 as comments were read back as context. |
| Fix | demo_backend.compact_ticket(): keep the newest 5 comments, cap each at 3,000 characters. Unit test: test_demo_backend.ContextSizeTests. |
| Fetch & summarize (KAN-4) after fix | Nine-section specification returned (Review Status, Open Questions, Sources, sections 1 to 9). |
| Finalize requirement | Approval box required; "Finalized specification ready for code generation." |
| Generate code | Ticket Summary, Classification, Code, Notes returned for ZCL_SALES_ORDER_DEMO. |
| Defect found in output | Class implements `if_oo_adt_classlistrun` (not an existing interface) while Notes claim IF_OO_ADT_CLASSRUN. Verification status in the reply was correctly "pending". New lint rule wrong_classrun_interface catches it. |
