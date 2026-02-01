+---------+        +-------------------+
|  User   | -----> | main() / CLI      |
+---------+        +-------------------+
                         |
                         | (prompt)
                         v
                 +-------------------+
                 | LLM Categorizer   |
                 | CATEGORY_SYSTEM   |
                 +-------------------+
                         |
                         | category + guidance
                         v
                 +-------------------+
                 | Storyteller LLM   |
                 | STORYTELLER_SYSTEM|
                 | + STORY_BLUEPRINT |
                 +-------------------+
                         |
                         | draft story
                         v
                 +-------------------+
                 | LLM Judge         |
                 | JUDGE_SYSTEM      |
                 +-------------------+
                         |
       +-----------------+------------------+
       |  pass & score>=threshold           |
       |  OR must_fix empty                 |
       v                                    v
+-------------------+              +-------------------+
| Final Story       |              | Rewriter LLM       |
| Print output      |              | REWRITER_SYSTEM    |
+-------------------+              +-------------------+
       |                                    |
       | (optional)                         | revised story
       v                                    v
+-------------------------+         (back to Judge; max rounds)
| Human feedback loop     |
| up to 3 iterations      |
+-------------------------+
       |
       v
+-------------------+
| Updated Final      |
| Print + Goodnight  |
+-------------------+

