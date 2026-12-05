# No database access inside loops
Do not place a SELECT statement inside LOOP AT, DO or WHILE. Read the data once with a set-based query (JOIN or FOR ALL ENTRIES with a guard on an empty table) into an internal table, then loop over the internal table or use READ TABLE with a sorted/hashed key. This avoids one database round trip per iteration and keeps runtime predictable.
