# Exception handling
Use class-based exceptions (CX_*) and TRY ... CATCH ... ENDTRY. Do not swallow exceptions silently; return a meaningful message or re-raise a specific exception. Avoid CATCH cx_root unless the code logs and re-raises.
